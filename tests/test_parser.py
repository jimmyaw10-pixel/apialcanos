from app.parser import format_cop, parse_amount, parse_list_response


SAMPLE = {
    "LastLogin": "2026-08-12 10:11:00",
    "data": {
        "nombre": "JUAN PEREZ",
        "codigo": "1234567",
        "numeroFactura": "175094686",
        "fechaEmision": "01/08/2026",
        "fechaVencimiento": "20/08/2026",
        "valorFactura": 33610,
        "detalleSaldo": [
            {
                "alias": "FACT",
                "tipoId": 1,
                "subtotal": 33610,
                "descripcion": "Factura de gas",
                "permitirAbonoParcial": False,
            },
            {
                "alias": "FNB",
                "tipoId": 2,
                "subtotal": 0,
                "descripcion": "Financiación",
                "permitirAbonoParcial": "true",
            },
        ],
    },
}


def test_parse_amount():
    assert parse_amount(33610) == 33610
    assert parse_amount("33610") == 33610
    assert parse_amount("$33,610") == 33610
    assert parse_amount("$33.610") == 33610
    assert format_cop(33610) == "$33,610"


def test_parse_ok():
    result = parse_list_response("1234567", SAMPLE, "http")
    assert result.ok is True
    assert result.encontrada is True
    assert result.factura is not None
    assert result.factura.nombre_titular == "JUAN PEREZ"
    assert result.factura.codigo_usuario == "1234567"
    assert result.factura.numero_factura == "175094686"
    assert result.factura.fecha_emision == "01/08/2026"
    assert result.factura.fecha_vencimiento == "20/08/2026"
    assert result.factura.valor_factura == 33610
    assert result.factura.saldo == 33610
    assert result.factura.estado_pago == "Por pagar"
    assert result.factura.pagada is False
    assert len(result.factura.detalle_saldo) == 2


def test_parse_pagada():
    payload = {
        "data": {
            "nombre": "ANA",
            "codigo": "99",
            "numeroFactura": "1",
            "valorFactura": 1000,
            "detalleSaldo": [{"alias": "FACT", "subtotal": 0}],
        }
    }
    result = parse_list_response("99", payload, "http")
    assert result.encontrada is True
    assert result.factura is not None
    assert result.factura.pagada is True
    assert result.factura.estado_pago == "Pagado"


def test_no_encontrado():
    result = parse_list_response("000", False, "http")
    assert result.ok is True
    assert result.encontrada is False
    assert "encontró" in result.mensaje.lower() or "no se" in result.mensaje.lower()


def test_codigo_usuario_mensaje():
    result = parse_list_response(
        "000",
        {"CodigoUsuario": ["Usuario no existe"], "data": {}},
        "http",
    )
    assert result.encontrada is False
    assert "Usuario no existe" in result.mensaje


if __name__ == "__main__":
    test_parse_amount()
    test_parse_ok()
    test_parse_pagada()
    test_no_encontrado()
    test_codigo_usuario_mensaje()
    print("parser ok")
