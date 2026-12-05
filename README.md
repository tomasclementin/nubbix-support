# nubbix-support

Servicio de triage de soporte de nivel 1 para **Nubbix**, un SaaS de gestión para pymes de LATAM. Recibe una consulta de un cliente en texto libre y devuelve un JSON validado con la categoría, una respuesta propuesta, la confianza del modelo y acciones sugeridas para el agente humano. Cada ejecución registra tokens, latencia y costo estimado.

> Proyecto Integrador del Módulo 1 de AI Engineering (Henry).

## Estado

| Parte | Estado |
|---|---|
| Cliente LLM multi-proveedor con fallback | Hecho |
| Registro de métricas (`data/metrics.jsonl`) | Hecho |
| Salida estructurada (Pydantic) y reintento | Hecho |
| CLI | Hecho |
| Prompts versionados en YAML | Pendiente |
| Dataset y suite de evals | Pendiente |
| Guardrails de entrada y salida | Pendiente |
| Seguridad adversarial (bonus) | Pendiente |

## Requisitos

- Python 3.13
- Una API key de [OpenRouter](https://openrouter.ai) (da acceso a modelos de OpenAI y de Anthropic con una sola clave)

## Instalación

```bash
git clone https://github.com/tomasclementin/nubbix-support.git
cd nubbix-support
python -m venv .venv
```

Activar el entorno virtual:

```powershell
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

Instalar dependencias y crear el archivo de configuración:

```bash
pip install -r requirements.txt
cp .env.example .env        # en PowerShell: Copy-Item .env.example .env
```

Editar `.env` con tu clave y los modelos a usar. El archivo `.env` está en `.gitignore`: nunca se sube al repositorio.

## Configuración

Todo se lee de variables de entorno (`.env.example` las documenta).

| Variable | Obligatoria | Default | Descripción |
|---|---|---|---|
| `OPENROUTER_API_KEY` | Sí | - | API key de OpenRouter. |
| `OPENAI_MODEL` | Sí | - | Modelo del proveedor `openai` (ej. `openai/gpt-oss-20b`). |
| `ANTHROPIC_MODEL` | Sí | - | Modelo del proveedor `anthropic` (ej. `anthropic/claude-haiku-5.5`). |
| `PROVIDER_ORDER` | No | `openai,anthropic` | Orden de los proveedores; el primero es el primario y el resto, fallback. |
| `OPENROUTER_BASE_URL` | No | `https://openrouter.ai/api/v1` | URL base de la API. |
| `LLM_TIMEOUT_S` | No | `30` | Timeout por llamada, en segundos. |
| `STRUCTURED_MAX_RETRIES` | No | `2` | Reintentos si el modelo no respeta el contrato JSON (hasta 3 llamadas por consulta). |
| `METRICS_PATH` | No | `data/metrics.jsonl` | Archivo de métricas. |
| `PRICING_PATH` | No | `data/pricing.json` | Tabla de precios para estimar el costo. |

## Uso

```bash
python -m src.main "No me llegó la factura de este mes"
```

Salida (stdout, JSON validado):

```json
{
  "answer": "Lo siento por el inconveniente. Por favor, revisa tu bandeja de spam o correo no deseado; la factura suele enviarse a la dirección de correo registrada en tu cuenta. Si no la encuentras, verifica que la dirección de correo esté correcta en la sección de configuración de tu cuenta y, si todo está correcto, podemos reenviarte la factura de inmediato.",
  "confidence": 0.9,
  "category": "billing",
  "actions": [
    "Verificar la dirección de correo electrónico en la configuración de la cuenta",
    "Reenviar la factura al correo proporcionado",
    "Escalar al equipo de facturación si el problema persiste"
  ]
}
```

Los avisos (por ejemplo, un fallback entre proveedores) salen por stderr, así que stdout contiene solo el JSON y otro sistema puede consumirlo directamente. Si la configuración falla, los proveedores no responden o el modelo no respeta el contrato tras todos los reintentos, la CLI imprime `Error: ...` por stderr y termina con código de salida `1` (`0` si todo salió bien).

## Contrato de salida

```
{answer, confidence, category, actions}
```

| Campo | Tipo | Descripción |
|---|---|---|
| `answer` | string (no vacío) | Respuesta propuesta para el cliente. |
| `confidence` | número entre 0 y 1 | Confianza del modelo en su respuesta. |
| `category` | `billing` \| `technical` \| `account` \| `other` | Categoría de la consulta. |
| `actions` | lista de strings | Acciones sugeridas para el agente humano. |

El modelo Pydantic está en `src/triage/schema.py`. La salida del modelo nunca se usa sin validar.

## Arquitectura

```
nubbix-support/
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
├── data/
│   ├── .gitkeep
│   ├── metrics.jsonl            # una línea por llamada al modelo (append-only)
│   └── pricing.json             # precios en USD por millón de tokens
├── docs/
│   └── decisiones.md            # detalle de las decisiones técnicas
├── evals/
│   └── .gitkeep                 # (pendiente) dataset y runner de evals
├── prompts/
│   └── .gitkeep                 # (pendiente) prompts versionados en YAML
└── src/
    ├── __init__.py
    ├── main.py                  # CLI
    ├── bootstrap.py             # composición: router + métricas + servicio de triage
    ├── config.py                # lectura y validación de variables de entorno
    ├── providers/               # capa de proveedores LLM
    │   ├── __init__.py
    │   ├── base.py              # interfaz Provider
    │   ├── models.py            # Message, LLMResponse
    │   ├── errors.py            # errores recuperables y fatales
    │   ├── openai_compatible.py # base común (SDK de OpenAI / OpenRouter)
    │   ├── openai_provider.py
    │   ├── anthropic_provider.py
    │   ├── factory.py
    │   └── router.py            # fallback ordenado entre proveedores
    ├── metrics/                 # registro de métricas
    │   ├── __init__.py
    │   ├── metered_provider.py  # decorador que mide y registra cada llamada
    │   ├── pricing.py           # estimación de costo desde data/pricing.json
    │   ├── recorder.py          # interfaz del registrador
    │   ├── jsonl_recorder.py    # implementación en JSONL
    │   └── models.py            # RequestMetrics
    └── triage/                  # salida estructurada
        ├── __init__.py
        ├── schema.py            # TriageResult (Pydantic)
        ├── service.py           # TriageService: validación + reintento
        └── errors.py            # InvalidOutputError
```

El flujo de una consulta: `TriageService` → `MeteredProvider` (mide) → `Router` (fallback) → proveedor concreto.

## Proveedores y fallback

Se usa OpenRouter con una sola API key para acceder a modelos de OpenAI y de Anthropic. Cada proveedor es una clase que implementa `Provider`; el `Router` también la implementa, por lo que el resto del código no distingue entre un proveedor y una cadena de ellos.

- **Errores recuperables** (cuota agotada, rate limit, timeout, error 5xx): el router pasa al siguiente proveedor de `PROVIDER_ORDER`.
- **Errores fatales** (API key inválida, request inválido): se propagan, porque otro proveedor fallaría igual.
- Los reintentos del SDK están desactivados (`max_retries=0`): la política de reintento y fallback es explícita y la latencia medida es la de una sola llamada.

Modelos actuales: `openai/gpt-oss-20b` (primario) y `anthropic/claude-haiku-5.5` (fallback).

## Salida estructurada y reintento

`TriageService` valida cada respuesta con Pydantic. Si no es un JSON válido o no cumple el contrato, reintenta enviando al modelo su respuesta anterior y el error de validación (repetir el mismo prompt con temperatura 0 devolvería casi seguro lo mismo). Antes de validar se quitan las vallas ` ```json `, un caso frecuente. Tras `STRUCTURED_MAX_RETRIES` reintentos fallidos se lanza `InvalidOutputError`.

Parámetros de la llamada: `temperature = 0.0` (clasificación lo más determinista posible y comparable entre evals) y `max_tokens = 1000` (margen para el JSON y para los tokens de razonamiento del modelo).

## Métricas

Cada llamada exitosa al modelo agrega una línea a `data/metrics.jsonl` (append-only). Un reintento por salida inválida suma su propia línea, porque consume tokens y costo. Los intentos fallidos del fallback no se registran como línea propia: su tiempo queda reflejado en `request_latency_s`.

Ejemplo real:

```json
{"timestamp": "2026-12-04T23:08:13.771Z", "status": "ok", "provider": "openai", "model": "openai/gpt-oss-20b", "prompt_tokens": 246, "completion_tokens": 275, "total_tokens": 521, "latency_s": 3.3398, "request_latency_s": 3.3399, "cost_usd": 4.588e-05, "error_type": null}
```

| Campo | Significado |
|---|---|
| `timestamp` | Momento de la request (UTC). |
| `status` | `ok` o error. |
| `provider`, `model` | Proveedor y modelo que respondieron. |
| `prompt_tokens`, `completion_tokens`, `total_tokens` | Consumo de tokens. |
| `latency_s` | Latencia de la llamada al proveedor que respondió. |
| `request_latency_s` | Latencia total de la request, incluido el tiempo de los fallbacks. |
| `cost_usd` | Costo estimado: tokens por los precios de `data/pricing.json`. |
| `error_type` | Tipo de error, o `null`. |

El archivo no guarda el texto de las consultas ni de las respuestas.

## Context engineering

> Pendiente: técnica elegida, versiones de prompt comparadas, qué se probó y por qué se eligió la versión final.

## Evals

> Pendiente: descripción del dataset, cómo correr `evals/runner.py` y tabla de resultados (score global y por categoría) por versión de prompt.

## Guardrails de seguridad

> Pendiente: guardrail de entrada, guardrail de salida y ejemplo concreto de una entrada adversarial (qué se detectó, qué decidió el sistema y por qué).

## Seguridad adversarial (bonus)

> Pendiente (opcional): suite de 10 prompts maliciosos, mitigación aplicada y efecto medido.

## Decisiones técnicas

Resumen; el detalle está en [`docs/decisiones.md`](docs/decisiones.md).

- **Una clase por proveedor**, para poder usar un SDK distinto si hace falta.
- **OpenRouter** como acceso único a modelos de OpenAI y Anthropic con una sola key.
- **Fallback en el router**, separado del reintento por salida inválida, que vive en `TriageService`.
- **Una línea de métricas por llamada al modelo**, en JSONL y sin base de datos.
- **Salida validada con Pydantic**; categorías alineadas con la consigna.
- **Credenciales solo por variable de entorno** y dependencias con versión fija en `requirements.txt`.

## Limitaciones

> Pendiente: completar al cerrar el proyecto.