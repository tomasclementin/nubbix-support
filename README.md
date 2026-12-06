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
| Prompts versionados en YAML (v1 zero-shot, v2 few-shot) | Hecho |
| Dataset y suite de evals | Hecho |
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
| `PROMPT_PATH` | No | `prompts/v1_zero_shot.yaml` | Prompt a usar (archivo YAML de `prompts/`). |
| `METRICS_PATH` | No | `data/metrics.jsonl` | Archivo de métricas. |
| `PRICING_PATH` | No | `data/pricing.json` | Tabla de precios para estimar el costo. |

## Uso

```bash
python -m src.main "No me llegó la factura de este mes"
```

Salida (stdout, JSON validado):

```json
{
  "answer": "¿Podrías confirmarme el correo asociado a tu cuenta y el número de factura que esperas recibir?",
  "confidence": 0.8,
  "category": "billing",
  "actions": [
    "Solicitar al cliente el correo y número de factura",
    "Verificar en el sistema si la factura fue generada y enviada"
  ]
}
```

Para usar otra versión de prompt, definí `PROMPT_PATH` en el `.env` (por ejemplo, `prompts/v2_few_shot.yaml`).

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
│   ├── __init__.py
│   ├── dataset.jsonl            # 40 casos etiquetados (10 por categoría)
│   └── runner.py                # runner de evals: score global y por categoría
├── prompts/
│   ├── v1_zero_shot.yaml        # prompt v1: zero-shot
│   └── v2_few_shot.yaml         # prompt v2: few-shot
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
        ├── prompts.py           # carga y validación de los prompts YAML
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

`TriageService` valida cada respuesta con Pydantic. Si no es un JSON válido o no cumple el contrato, reintenta enviando al modelo su respuesta anterior y el error de validación (repetir el mismo prompt con temperatura 0 devolvería casi seguro lo mismo). Antes de validar se quitan las vallas ` ```json `, un caso frecuente. Tras `STRUCTURED_MAX_RETRIES` reintentos fallidos se lanza `InvalidOutputError`. El texto del mensaje de reintento vive en el YAML del prompt, no en el código.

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

Los prompts viven en `prompts/*.yaml`, un archivo por versión, fuera del código. Cada archivo define `name`, `technique`, `description`, `system`, `examples` (opcional) y `retry` (mensaje de reintento). `src/triage/prompts.py` los carga y valida con Pydantic: si el YAML está mal formado, un ejemplo no cumple el contrato o al mensaje de reintento le falta la marca `{error}`, la CLI falla al iniciar con un mensaje claro.

| Versión | Técnica | Qué incluye |
|---|---|---|
| `v1_zero_shot` | zero-shot | Instrucciones, esquema JSON, definición de categorías y reglas; sin ejemplos. |
| `v2_few_shot` | few-shot | Lo mismo que v1 y cinco ejemplos (uno por categoría y uno ambiguo). |

Las dos versiones comparten exactamente el mismo `system`: lo único que cambia es la presencia de ejemplos, así que cualquier diferencia medida se puede atribuir a ellos. Se descartó chain-of-thought porque el contrato no tiene un campo para el razonamiento y el modelo primario ya razona internamente.

**Iteración.** El primer prompt (provisorio, sin reglas) hacía que el modelo inventara detalles de Nubbix, por ejemplo una "sección de configuración de tu cuenta", con `confidence` 0,9. Se agregaron reglas al `system`: no inventar políticas, plazos ni funciones; pedir datos al cliente si falta información; y rangos de `confidence` según la información disponible.

La versión activa se elige con `PROMPT_PATH`.

**Versión elegida: `v1_zero_shot`** (es el default). El criterio se fijó antes de correr los evals: gana la versión con mayor score global y, si empatan o difieren en un solo caso, la más barata. Resultados (detalle en [Evals](#evals)):

- v1 acertó los 40 casos y v2 acertó 39 (97,5 %); en los dos casos las 40 salidas fueron válidas.
- v1 es además más barata (~15 % menos de costo por consulta) y más rápida (~25 % menos de latencia), porque no carga los cinco ejemplos: v2 envía 2,25 veces más tokens de prompt.
- La diferencia de un caso no es estadísticamente significativa, y el dataset no alcanza para decir que few-shot es peor. Lo que muestran los evals es que, para este problema y este modelo, los ejemplos no mejoran el resultado y sí aumentan el costo; por eso se queda la versión más simple.

## Evals

Los evals sirven para comparar las versiones de prompt con datos y no con intuición.

**Dataset** (`evals/dataset.jsonl`): 40 consultas, 10 por categoría, una por línea:

```json
{"id": "billing-01", "query": "Me llegó la factura de este mes con un monto mayor al de mi plan", "category": "billing"}
```

Cada categoría tiene casos claros y casos difíciles (tono informal, errores de tipeo, consultas que podrían encajar en dos categorías). Para los ambiguos, la etiqueta es la categoría de lo principal que pide el cliente: por ejemplo, "quiero cambiar el correo al que llegan las facturas" es `account` porque modifica datos de la cuenta. El dataset se redactó con ayuda de IA (Claude). Ninguna consulta repite los ejemplos de `v2_few_shot`, para no inflar su score.

**Runner** (`evals/runner.py`): un script simple, sin framework de testing.

```bash
python -m evals.runner                              # todos los prompts de prompts/
python -m evals.runner prompts/v1_zero_shot.yaml    # uno solo
```

Mide el accuracy de `category` (global y por categoría; una salida inválida cuenta como error), el porcentaje de salidas válidas y los promedios por consulta de tokens, latencia y costo, con los reintentos incluidos. No escribe en `data/metrics.jsonl`. Si el proveedor falla, la corrida se corta: una falla de infraestructura no es un resultado del modelo.

**Resultados.** Modelo `openai/gpt-oss-20b`, `temperature = 0.0`, una corrida por versión y sin avisos de fallback a otro proveedor.

| Prompt | Score global | Salida válida | Tokens prompt (prom.) | Tokens completion (prom.) | Latencia s (prom.) | Costo USD (prom.) |
|---|---|---|---|---|---|---|
| v1_zero_shot | 100,0 % (40/40) | 40/40 | 499 | 353 | 4,31 | 0,000064 |
| v2_few_shot | 97,5 % (39/40) | 40/40 | 1123 | 297 | 5,76 | 0,000075 |

| Categoría | v1_zero_shot | v2_few_shot |
|---|---|---|
| billing | 100,0 % (10/10) | 100,0 % (10/10) |
| technical | 100,0 % (10/10) | 100,0 % (10/10) |
| account | 100,0 % (10/10) | 90,0 % (9/10) |
| other | 100,0 % (10/10) | 100,0 % (10/10) |

El único caso fallado es `account-08` en v2 ("Quiero cambiar el correo al que llegan las facturas"): esperada `account`, predicha `billing`. Es justamente uno de los casos ambiguos, y la etiqueta responde a una regla de etiquetado, por lo que `billing` también es una lectura razonable.

**Limitaciones de esta evaluación**

- **El dataset es chico y resultó fácil.** v1 llegó al 100 %, así que no distingue bien entre versiones: un caso de diferencia no es concluyente.
- **Una sola corrida por versión.** Con `temperature = 0.0` y un solo modelo, no se midió la variabilidad entre corridas.
- **Solo evalúa la clasificación.** No mide la calidad de `answer` ni de `actions`, que requeriría un juez LLM o revisión manual.
- **Riesgo de sobreajuste.** Los prompts se ajustaron antes de correr este dataset, pero no a partir de sus resultados.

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
- **Prompts versionados en YAML**, con v1 y v2 idénticas salvo por los ejemplos, para poder comparar con evals.
- **Prompt elegido: `v1_zero_shot`**, por mayor score, menor costo y menor latencia en los evals.
- **Evals con un script simple**: accuracy de `category` global y por categoría, sin escribir en `data/metrics.jsonl`.
- **Credenciales solo por variable de entorno** y dependencias con versión fija en `requirements.txt`.

## Limitaciones

> Pendiente: completar al cerrar el proyecto.