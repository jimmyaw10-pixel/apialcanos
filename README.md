# API de consulta de facturas Alcanos

Consulta facturas del portal público [pagosvirtuales.alcanosesp.com](https://pagosvirtuales.alcanosesp.com/) usando el **código de usuario** o la **referencia de pago electrónico** (parte superior de la factura) y las devuelve en JSON.

No inicia pagos (PayU/Wompi). Solo lee el mismo resultado que aparece al pulsar **Continuar**.

## Qué devuelve

| Campo | Descripción |
| --- | --- |
| `nombre_titular` | Nombre del suscriptor |
| `codigo_usuario` | Código de usuario |
| `numero_factura` | Número de factura |
| `fecha_emision` | Fecha de emisión |
| `fecha_vencimiento` | Fecha de vencimiento |
| `valor_factura` | Valor de la factura en pesos |
| `saldo` | Saldo tipo FACT (pago total) |
| `estado_pago` | `Por pagar` o `Pagado` |
| `pagada` | `true` / `false` |
| `detalle_saldo` | Conceptos FACT, FNB, INH, NOINH |

## Endpoints

```
GET  /
GET  /health
GET  /api
GET  /api/v1/facturas/{codigo}
GET  /api/v1/consulta?codigo=1234567
POST /api/v1/consulta
     { "codigo": "1234567" }
POST /api/v1/lote
     { "codigos": ["1234567", "7654321"] }
```

Documentación interactiva: `/docs`

### Ejemplo de respuesta

```json
{
  "ok": true,
  "codigo_consultado": "1234567",
  "encontrada": true,
  "mensaje": "Factura encontrada",
  "factura": {
    "nombre_titular": "JUAN PEREZ",
    "codigo_usuario": "1234567",
    "numero_factura": "175094686",
    "fecha_emision": "01/08/2026",
    "fecha_vencimiento": "20/08/2026",
    "valor_factura": 33610,
    "valor_factura_formato": "$33,610",
    "saldo": 33610,
    "saldo_formato": "$33,610",
    "estado_pago": "Por pagar",
    "pagada": false,
    "ultimo_ingreso": "2026-08-12 10:11:00",
    "detalle_saldo": [
      {
        "alias": "FACT",
        "tipo_id": 1,
        "descripcion": "Factura de gas",
        "subtotal": 33610,
        "subtotal_formato": "$33,610",
        "permitir_abono_parcial": false
      }
    ]
  },
  "motor": "http"
}
```

Si el código no existe:

```json
{
  "ok": true,
  "codigo_consultado": "0000000",
  "encontrada": false,
  "mensaje": "No se encontró información del usuario",
  "factura": null,
  "motor": "http"
}
```

## Uso

```bash
curl "http://localhost:8001/api/v1/facturas/1234567"
```

Con API key (si configuraste `API_KEY`):

```bash
curl -H "X-API-Key: tu-clave" "http://localhost:8001/api/v1/facturas/1234567"
```

## Cómo funciona

El portal no publica un JSON oficial. Esta API replica el flujo público:

1. Abre https://pagosvirtuales.alcanosesp.com/
2. Completa reCAPTCHA v3 (acción `list`)
3. Envía `POST list.php` con `pf_numero` (el código) y el token
4. Mapea `data.nombre`, `numeroFactura`, `valorFactura` y `detalleSaldo` a JSON

Motores:

- `http`: CapSolver/2Captcha + `list.php` (rápido)
- `browser`: Chromium llena el formulario y captura la respuesta
- `auto`: intenta HTTP y, si falla, usa el navegador

## Desarrollo local

```bash
cd "api alcanos"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
copy .env.example .env
```

En `.env` pon tu `CAPTCHA_API_KEY` de CapSolver (la misma de la API IBAL sirve). Luego:

```bash
uvicorn app.main:app --reload --port 8001
```

Abre http://localhost:8001 y http://localhost:8001/docs

Sin Chromium, fuerza HTTP:

```bash
set ALCANOS_ENGINE=http
uvicorn app.main:app --reload --port 8001
```

## Despliegue en Railway

El `Dockerfile` ya escucha `$PORT` y el healthcheck es `/health`. Chromium no arranca hasta la primera consulta con motor `browser`.

1. Sube **solo** la carpeta `api alcanos` (nuevo repo) **o**, si el repo es `api nueva`, en el servicio pon **Root Directory** = `api alcanos`.
2. Settings → Build: **Dockerfile** (Railway lo detecta solo).
3. Settings → Deploy → Healthcheck Path = `/health`.
4. La `CAPTCHA_API_KEY` de CapSolver ya va en el `Dockerfile` y en `app/config.py` (la misma de IBAL). No hace falta cargarla a mano en Railway.
5. Resources: **1 GB RAM** (Chromium no corre bien con 512 MB).
6. Generate Domain. Prueba:

```
https://TU-SERVICIO.up.railway.app/health
https://TU-SERVICIO.up.railway.app/api/v1/facturas/CODIGO
```
