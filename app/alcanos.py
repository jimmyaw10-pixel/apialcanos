import logging
import random
import re
from typing import Optional

import httpx
from bs4 import BeautifulSoup

from app.captcha_solver import CaptchaSolverError, solve_recaptcha_v3, solver_disponible
from app.config import settings
from app.models import ConsultaResponse
from app.parser import parse_list_response

logger = logging.getLogger("alcanos")

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

CODIGO_RE = re.compile(r"^\d{3,20}$")
SITEKEY_RE = re.compile(r"render=([0-9A-Za-z_-]{20,})")

_playwright = None
_browser = None


class ConsultaError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def validar_codigo(codigo: str) -> str:
    value = (codigo or "").strip()
    if not CODIGO_RE.match(value):
        raise ConsultaError(
            "El código de usuario o referencia debe contener solo dígitos (3 a 20).",
            status_code=400,
        )
    return value


def _headers() -> dict[str, str]:
    return {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Accept-Language": "es-CO,es;q=0.9,en;q=0.8",
        "Origin": "https://pagosvirtuales.alcanosesp.com",
        "Referer": settings.alcanos_base_url,
        "X-Requested-With": "XMLHttpRequest",
    }


def _extract_sitekey(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    form = soup.find("form", {"name": "pform"}) or soup.find(id="pform")
    if form and form.get("data-recaptcha-sitekey"):
        return str(form["data-recaptcha-sitekey"])
    match = SITEKEY_RE.search(html)
    if match:
        return match.group(1)
    return settings.recaptcha_site_key


def _parse_http_body(response: httpx.Response) -> object:
    content_type = (response.headers.get("content-type") or "").lower()
    text = response.text
    if "json" in content_type:
        try:
            return response.json()
        except Exception:
            return text
    stripped = text.strip()
    if stripped.lower() in {"false", "true", "null"} or stripped[:1] in {"{", "["}:
        try:
            return response.json()
        except Exception:
            return text
    return text


async def consultar_http(codigo: str) -> ConsultaResponse:
    if not solver_disponible():
        raise ConsultaError(
            "Se requiere CapSolver o 2Captcha configurado para consultar Alcanos por HTTP.",
            status_code=502,
        )
    timeout = httpx.Timeout(settings.alcanos_timeout_seconds)
    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        headers={**_headers(), "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"},
    ) as client:
        landing = await client.get(settings.alcanos_base_url)
        landing.raise_for_status()
        site_key = _extract_sitekey(landing.text)
        try:
            token = await solve_recaptcha_v3(
                page_url=settings.alcanos_base_url,
                site_key=site_key,
                action=settings.recaptcha_action,
            )
        except CaptchaSolverError:
            raise
        client.headers.update(_headers())
        result = await client.post(
            settings.alcanos_list_url,
            params={"update": random.random()},
            data={"pf_numero": codigo, "token": token},
        )
        result.raise_for_status()
        return parse_list_response(codigo, _parse_http_body(result), "http")


async def start_browser() -> None:
    global _playwright, _browser
    if _browser is not None:
        return
    from playwright.async_api import async_playwright

    _playwright = await async_playwright().start()
    _browser = await _playwright.chromium.launch(
        headless=True,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-gpu",
        ],
    )
    logger.info("Chromium iniciado para Alcanos")


async def stop_browser() -> None:
    global _playwright, _browser
    if _browser is not None:
        await _browser.close()
        _browser = None
    if _playwright is not None:
        await _playwright.stop()
        _playwright = None


async def consultar_browser(codigo: str) -> ConsultaResponse:
    from playwright.async_api import TimeoutError as PlaywrightTimeout

    await start_browser()
    if _browser is None:
        raise ConsultaError("No se pudo iniciar Chromium para consultar Alcanos.")

    context = await _browser.new_context(
        user_agent=USER_AGENT,
        locale="es-CO",
        viewport={"width": 1280, "height": 800},
    )
    page = await context.new_page()
    try:
        await page.goto(settings.alcanos_base_url, wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_selector("#pform input[name='pf_numero']", timeout=30000)
        await page.wait_for_function(
            "typeof grecaptcha !== 'undefined' && typeof grecaptcha.execute === 'function'",
            timeout=30000,
        )
        await page.fill("#pform input[name='pf_numero']", codigo)
        async with page.expect_response(
            lambda response: "list.php" in response.url and response.request.method == "POST",
            timeout=90000,
        ) as waiter:
            await page.click("#pform button[type='submit']")
        response = await waiter.value
        try:
            payload = await response.json()
        except Exception:
            payload = await response.text()
        return parse_list_response(codigo, payload, "browser")
    except PlaywrightTimeout as exc:
        raise ConsultaError(
            "El portal Alcanos no respondió a tiempo. Reintenta en unos segundos."
        ) from exc
    except ConsultaError:
        raise
    except Exception as exc:
        raise ConsultaError(f"No se pudo consultar el portal Alcanos: {exc}") from exc
    finally:
        await context.close()


async def consultar_factura(codigo: str) -> ConsultaResponse:
    codigo = validar_codigo(codigo)
    engine = settings.alcanos_engine.lower().strip()
    if engine == "http":
        try:
            return await consultar_http(codigo)
        except CaptchaSolverError as exc:
            raise ConsultaError(str(exc), status_code=502) from exc
    if engine == "browser":
        return await consultar_browser(codigo)

    if solver_disponible():
        try:
            return await consultar_http(codigo)
        except ConsultaError as exc:
            if exc.status_code == 400:
                raise
            logger.warning("HTTP Alcanos falló; usando navegador: %s", exc)
        except Exception as exc:
            logger.warning("HTTP Alcanos falló; usando navegador: %s", exc)
    return await consultar_browser(codigo)
