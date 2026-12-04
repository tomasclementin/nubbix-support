# Decisiones técnicas - nubbix-support

## Estado actual
- Hecho: capa providers (src/providers, config, factory, router), CLI `python -m src.main`, métricas en data/metrics.jsonl.
- Próximo paso: salida estructurada con Pydantic + reintento ante respuesta no parseable.
- Pendiente: prompts versionados en YAML, dataset y evals, guardrails, README.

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
- Probado: forzando un modelo inexistente en OPENAI_MODEL.

### 4. Métricas: una línea por request
- Decisión: data/metrics.jsonl append-only, una línea por request.
- Campos: timestamp, status, provider, model, tokens, latencias, cost_usd, error_type.
- Descartado: registrar cada intento fallido del fallback (no responde a una pregunta concreta de costo/latencia).

### 5. Principios
- SOLID en todo el proyecto.
- Claves solo por variable de entorno (.env fuera del repo, .env.example incluido).

## Contrato de salida
{answer, confidence, category, actions}
category: facturación | técnico | cuenta | otros