import json
import re
from typing import Any, Optional

from app.models import ConsultaResponse, DetalleSaldo, Factura

MENSAJE_NO_ENCONTRADO = "No se encontró información del usuario"


def parse_amount(value: Any) -> Optional[int]:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(round(value))
    text = str(value).strip()
    if not text:
        return None
    cleaned = re.sub(r"[^\d,.\-]", "", text)
    if not cleaned or cleaned in {".", ",", "-", "-.", "-,"}:
        return None
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        parts = cleaned.split(",")
        cleaned = "".join(parts[:-1]) + "." + parts[-1] if len(parts[-1]) == 2 else "".join(parts)
    try:
        return int(round(float(cleaned)))
    except ValueError:
        digits = re.sub(r"\D", "", text)
        return int(digits) if digits else None


def format_cop(value: Optional[int]) -> Optional[str]:
    if value is None:
        return None
    return f"${value:,.0f}"


def _as_bool(value: Any) -> Optional[bool]:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "si", "sí", "yes"}


def _join_mensajes(value: Any) -> Optional[str]:
    if value is None or value is False:
        return None
    if isinstance(value, list):
        parts = [str(item).strip() for item in value if str(item).strip()]
        return " ".join(parts) if parts else None
    text = str(value).strip()
    return text or None


def _loads(payload: Any) -> Any:
    if isinstance(payload, (bytes, bytearray)):
        payload = payload.decode("utf-8", errors="replace")
    if isinstance(payload, str):
        text = payload.strip()
        if not text or text.lower() == "false":
            return False
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"raw": text}
    return payload


def parse_list_response(codigo: str, payload: Any, motor: str) -> ConsultaResponse:
    data = _loads(payload)
    if data is False or data is None:
        return ConsultaResponse(
            ok=True,
            codigo_consultado=codigo,
            encontrada=False,
            mensaje=MENSAJE_NO_ENCONTRADO,
            factura=None,
            motor=motor,
        )
    if not isinstance(data, dict):
        return ConsultaResponse(
            ok=False,
            codigo_consultado=codigo,
            encontrada=False,
            mensaje="El portal Alcanos devolvió una respuesta inesperada.",
            factura=None,
            motor=motor,
            debug_texto=str(data)[:500],
        )

    mensajes = _join_mensajes(data.get("CodigoUsuario"))
    inner = data.get("data") if isinstance(data.get("data"), dict) else data
    detalle = inner.get("detalleSaldo") if isinstance(inner, dict) else None

    if not isinstance(detalle, list):
        return ConsultaResponse(
            ok=True,
            codigo_consultado=codigo,
            encontrada=False,
            mensaje=mensajes or MENSAJE_NO_ENCONTRADO,
            factura=None,
            motor=motor,
            debug_texto=str(data)[:500] if not inner else None,
        )

    items: list[DetalleSaldo] = []
    for raw in detalle:
        if not isinstance(raw, dict):
            continue
        subtotal = parse_amount(raw.get("subtotal"))
        items.append(
            DetalleSaldo(
                alias=str(raw.get("alias") or "") or None,
                tipo_id=parse_amount(raw.get("tipoId")),
                descripcion=(str(raw.get("descripcion")).strip() if raw.get("descripcion") else None),
                subtotal=subtotal,
                subtotal_formato=format_cop(subtotal),
                permitir_abono_parcial=_as_bool(raw.get("permitirAbonoParcial")),
            )
        )

    fact = next((item for item in items if (item.alias or "").upper() == "FACT"), None)
    saldo = fact.subtotal if fact else parse_amount(inner.get("valorFactura"))
    valor = parse_amount(inner.get("valorFactura"))
    pagada = saldo is not None and saldo <= 0
    estado = "Pagado" if pagada else "Por pagar"

    factura = Factura(
        nombre_titular=str(inner.get("nombre") or "").strip() or None,
        codigo_usuario=str(inner.get("codigo") or codigo).strip() or codigo,
        numero_factura=str(inner.get("numeroFactura") or "").strip() or None,
        fecha_emision=str(inner.get("fechaEmision") or "").strip() or None,
        fecha_vencimiento=str(inner.get("fechaVencimiento") or "").strip() or None,
        valor_factura=valor,
        valor_factura_formato=format_cop(valor),
        saldo=saldo,
        saldo_formato=format_cop(saldo),
        estado_pago=estado,
        pagada=pagada,
        ultimo_ingreso=str(data.get("LastLogin") or "").strip() or None,
        detalle_saldo=items,
    )

    return ConsultaResponse(
        ok=True,
        codigo_consultado=codigo,
        encontrada=True,
        mensaje="Factura encontrada" if not pagada else "Factura encontrada (pagada)",
        factura=factura,
        motor=motor,
    )
