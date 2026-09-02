import asyncio
import logging
from typing import Any, Optional

import httpx

from app.config import settings

logger = logging.getLogger("captcha")


class CaptchaSolverError(Exception):
    pass


def solver_disponible() -> bool:
    mode = (settings.captcha_solver or "").strip().lower()
    return bool(settings.captcha_api_key and mode in {"2captcha", "capsolver", "auto"})


def _task_types() -> list[str]:
    primary = (settings.captcha_task_type or "ReCaptchaV3M1TaskProxyLess").strip()
    fallbacks = [
        "ReCaptchaV3M1TaskProxyLess",
        "ReCaptchaV3TaskProxyLess",
        "ReCaptchaV3EnterpriseTaskProxyLess",
    ]
    ordered = [primary] + [t for t in fallbacks if t != primary]
    seen: set[str] = set()
    out: list[str] = []
    for task_type in ordered:
        if task_type not in seen:
            seen.add(task_type)
            out.append(task_type)
    return out


async def _capsolver_create_task(client: httpx.AsyncClient, task: dict[str, Any]) -> str:
    res = await client.post(
        "https://api.capsolver.com/createTask",
        json={"clientKey": settings.captcha_api_key, "task": task},
    )
    try:
        data = res.json()
    except Exception as exc:
        raise CaptchaSolverError(
            f"CapSolver respuesta inválida (HTTP {res.status_code}): {res.text[:300]}"
        ) from exc
    if data.get("errorId"):
        code = data.get("errorCode") or "ERROR"
        desc = data.get("errorDescription") or data
        raise CaptchaSolverError(f"CapSolver {code}: {desc}")
    task_id = data.get("taskId")
    if not task_id:
        raise CaptchaSolverError(f"CapSolver sin taskId: {data}")
    return str(task_id)


async def _poll_capsolver(client: httpx.AsyncClient, task_id: str) -> str:
    for _ in range(40):
        await asyncio.sleep(2)
        res = await client.post(
            "https://api.capsolver.com/getTaskResult",
            json={"clientKey": settings.captcha_api_key, "taskId": task_id},
        )
        res.raise_for_status()
        data = res.json()
        if data.get("errorId"):
            raise CaptchaSolverError(f"CapSolver: {data.get('errorDescription', data)}")
        if data.get("status") == "ready":
            solution = data.get("solution") or {}
            token = solution.get("gRecaptchaResponse") or solution.get("token")
            if token:
                logger.info("CapSolver token listo (score: %s)", solution.get("score"))
                return str(token)
            break
        if data.get("status") == "failed":
            raise CaptchaSolverError(f"CapSolver falló: {data}")
    raise CaptchaSolverError("CapSolver no devolvió token a tiempo")


async def _solve_capsolver(page_url: str, site_key: str, action: str) -> str:
    last_error: Optional[Exception] = None
    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
        for task_type in _task_types():
            task = {
                "type": task_type,
                "websiteURL": page_url,
                "websiteKey": site_key,
                "pageAction": action,
            }
            try:
                task_id = await _capsolver_create_task(client, task)
                logger.info("CapSolver tarea %s (%s)", task_id, task_type)
                return await _poll_capsolver(client, task_id)
            except CaptchaSolverError as exc:
                last_error = exc
                logger.warning("CapSolver %s falló: %s", task_type, exc)
    if last_error:
        raise last_error
    raise CaptchaSolverError("CapSolver no pudo crear ninguna tarea reCAPTCHA")


async def _poll_2captcha(client: httpx.AsyncClient, task_id: str) -> str:
    for _ in range(40):
        await asyncio.sleep(5)
        res = await client.get(
            "https://2captcha.com/res.php",
            params={
                "key": settings.captcha_api_key,
                "action": "get",
                "id": task_id,
                "json": 1,
            },
        )
        res.raise_for_status()
        data = res.json()
        if data.get("status") == 1:
            token = data.get("request")
            if token:
                return str(token)
            break
        if data.get("request") != "CAPCHA_NOT_READY":
            raise CaptchaSolverError(f"2captcha: {data.get('request', data)}")
    raise CaptchaSolverError("2captcha no devolvió token a tiempo")


async def _solve_2captcha(page_url: str, site_key: str, action: str) -> str:
    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
        create = await client.get(
            "https://2captcha.com/in.php",
            params={
                "key": settings.captcha_api_key,
                "method": "userrecaptcha",
                "version": "v3",
                "googlekey": site_key,
                "pageurl": page_url,
                "action": action,
                "min_score": settings.captcha_min_score,
                "json": 1,
            },
        )
        create.raise_for_status()
        payload = create.json()
        if payload.get("status") != 1:
            raise CaptchaSolverError(f"2captcha create: {payload.get('request', payload)}")
        return await _poll_2captcha(client, str(payload["request"]))


async def solve_recaptcha_v3(
    page_url: Optional[str] = None,
    site_key: Optional[str] = None,
    action: Optional[str] = None,
) -> str:
    page_url = page_url or settings.alcanos_base_url
    site_key = site_key or settings.recaptcha_site_key
    action = action or settings.recaptcha_action
    mode = (settings.captcha_solver or "capsolver").strip().lower()
    if mode in {"capsolver", "auto"}:
        return await _solve_capsolver(page_url, site_key, action)
    if mode == "2captcha":
        return await _solve_2captcha(page_url, site_key, action)
    raise CaptchaSolverError(f"Proveedor de captcha desconocido: {mode}")
