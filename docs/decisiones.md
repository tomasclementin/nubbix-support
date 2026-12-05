# Decisiones técnicas - nubbix-support

## Estado actual
- Hecho: capa providers (src/providers, config, factory, router), métricas en data/metrics.jsonl, salida estructurada con Pydantic + reintento ante respuesta no parseable (src/triage), CLI `python -m src.main "consulta"` probada contra OpenRouter.
- Próximo paso: prompts versionados en YAML (hoy el system prompt es provisorio, en src/triage/service.py).
- Pendiente: dataset y evals, guardrails, README.

## Decisiones

### 1. Una clase por proveedor
- Decisión: OpenAIProvider y ClaudeProvider son clases separadas que heredan de Provider.
- Por qué: permite usar un SDK distinto por proveedor si hace falta.
- Descartado: un único cliente parametrizado por modelo.

### 2. Acceso a modelos vía OpenRouter
- Decisión: una sola API key de OpenRouter para modelos de OpenAI y Anthropic.
- Modelos actuales: openai/gpt-oss-20b (primario), anthropic/claude-haiku-5.5 (fallback).

### 3. Router con fallback
- Decisión: si el primario falla con QuotaError, el router pasa al siguiente proveedor.
- Probado: forzando un modelo inexistente en OPENAI_MODEL y con un error 402 real de OpenRouter (créditos insuficientes).

### 4. Métricas: una línea por llamada al modelo
- Decisión: data/metrics.jsonl append-only, una línea por llamada exitosa al modelo. Un reintento por salida inválida suma su propia línea, porque consume tokens y costo.
- Campos: timestamp, status, provider, model, tokens, latencias, cost_usd, error_type.
- Descartado: registrar cada intento fallido del fallback (no consume tokens ni responde a una pregunta concreta de costo/latencia). Su tiempo sí queda reflejado en request_latency_s.

### 5. Salida estructurada con Pydantic
- Decisión: modelo TriageResult en src/triage/schema.py; category es un Literal con los valores de la consigna (billing | technical | account | other) y confidence se valida entre 0 y 1.
- Por qué: contrato estable para quien consuma el servicio; la salida nunca se usa sin validar.

### 6. Reintento por salida inválida
- Decisión: lo hace TriageService, por encima de MeteredProvider y del router. Fallback (falla del proveedor) y reintento (el modelo respondió mal) son problemas distintos y viven en capas distintas.
- En el reintento se le envía al modelo su respuesta anterior y el error de validación; repetir el mismo prompt con temperature 0 devolvería casi seguro lo mismo.
- Antes de validar se quitan las vallas ```json, un caso frecuente. No hay otro parseo tolerante.
- Máximo de reintentos: STRUCTURED_MAX_RETRIES (default 2, es decir hasta 3 llamadas). Si se agotan, se lanza InvalidOutputError y la CLI termina con exit code 1 y el mensaje por stderr.

### 7. Parámetros del modelo y constantes
- Decisión: temperature 0.0 (clasificación lo más determinista y comparable entre evals) y max_tokens 1000 (margen para el JSON y para los tokens de razonamiento de gpt-oss). Son constantes con nombre en src/triage/service.py. 1000 no está medido: es el primero a subir si los evals muestran respuestas cortadas.
- Los valores ajustables viven en una sola fuente de verdad (config.py o una constante), sin duplicados.
- Dependencias directas con versión fija en requirements.txt.

### 8. Principios
- SOLID en todo el proyecto.
- Claves solo por variable de entorno (.env fuera del repo, .env.example incluido).

## Contrato de salida
{answer, confidence, category, actions}
category: billing | technical | account | other