from typing import Optional

from pydantic import BaseModel, Field


class DetalleSaldo(BaseModel):
    alias: Optional[str] = Field(None, description="FACT, FNB, INH, NOINH")
    tipo_id: Optional[int] = None
    descripcion: Optional[str] = None
    subtotal: Optional[int] = Field(None, description="Saldo de este concepto en pesos")
    subtotal_formato: Optional[str] = None
    permitir_abono_parcial: Optional[bool] = None


class Factura(BaseModel):
    nombre_titular: Optional[str] = Field(None, description="Nombre del suscriptor")
    codigo_usuario: Optional[str] = Field(None, description="Código de usuario Alcanos")
    numero_factura: Optional[str] = Field(None, description="Número de factura")
    fecha_emision: Optional[str] = Field(None, description="Fecha de emisión")
    fecha_vencimiento: Optional[str] = Field(
        None, description="Fecha de vencimiento / pago oportuno"
    )
    valor_factura: Optional[int] = Field(None, description="Valor de la factura en pesos")
    valor_factura_formato: Optional[str] = None
    saldo: Optional[int] = Field(None, description="Saldo tipo FACT (pago total) en pesos")
    saldo_formato: Optional[str] = None
    estado_pago: Optional[str] = Field(None, description="Por pagar o Pagado")
    pagada: Optional[bool] = None
    ultimo_ingreso: Optional[str] = Field(None, description="LastLogin del portal")
    detalle_saldo: list[DetalleSaldo] = Field(default_factory=list)


class ConsultaResponse(BaseModel):
    ok: bool
    codigo_consultado: str
    encontrada: bool
    mensaje: str
    factura: Optional[Factura] = None
    motor: str = Field(description="Motor usado: http o browser")
    debug_texto: Optional[str] = Field(
        None, description="Detalle cuando no se pudo leer la factura"
    )


class ErrorResponse(BaseModel):
    ok: bool = False
    error: str
    detalle: Optional[str] = None
