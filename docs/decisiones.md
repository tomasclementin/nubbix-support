# Decisiones técnicas - nubbix-support

## Estado actual
- Hecho: capa providers (src/providers, config, factory, router), métricas en data/metrics.jsonl, salida estructurada con Pydantic + reintento ante respuesta no parseable (src/triage), prompts versionados en YAML (v1 zero-shot y v2 few-shot), CLI `python -m src.main "consulta"` probada contra OpenRouter con ambos prompts.
- Hecho también: dataset de 40 casos y runner de evals; v1 elegido como prompt por defecto; guardrails de entrada y salida, probados con el modelo real y en los evals (0/40 bloqueos); prueba en limpio del repo; bonus adversarial medido (6/10 ataques exitosos sin guardrails y 2/10 con ellos).
- Próximo paso: entrega final (el enlace al repo ya está publicado).
- Pendiente: nada obligatorio. Mejora posible: cerrar las dos brechas adversariales (paráfrasis de cambio de rol y pedido de traducir el prompt).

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

### 8. Prompts versionados en YAML
- Decisión: un archivo por versión en prompts/ (name, technique, description, system, examples, retry). Ningún texto de prompt queda en el código, incluido el mensaje de reintento.
- Versiones: v1_zero_shot y v2_few_shot comparten exactamente el mismo system; difieren solo en cinco ejemplos. Así cualquier diferencia en los evals se atribuye a una sola variable.
- Reglas del system, surgidas de una corrida real: con el prompt provisorio el modelo inventaba detalles de Nubbix y daba confidence 0.9. Se agregó: no inventar políticas, plazos ni funciones; pedir datos si falta información; rangos de confidence.
- Descartado: chain-of-thought (el contrato no tiene campo de razonamiento y gpt-oss ya razona internamente). Una posible v3 con reglas de seguridad se evaluaría junto con la parte adversarial.
- Carga: src/triage/prompts.py valida el YAML con Pydantic (los ejemplos deben cumplir el contrato y el retry debe incluir {error}); un prompt inválido o inexistente es un ConfigError.
- Selección: variable PROMPT_PATH. El default es v1_zero_shot, elegido con los evals (decisión 9).
- Los ejemplos de v2 no deben aparecer en evals/dataset.jsonl, para no inflar su score.

### 9. Evals y elección del prompt
- Dataset: evals/dataset.jsonl, 40 casos (10 por categoría) con {id, query, category}; incluye casos claros y difíciles. Etiquetado de ambiguos: gana la categoría de lo principal que pide el cliente. Redactado con ayuda de IA; sin consultas repetidas de los ejemplos de v2.
- Métrica: accuracy de category, global y por categoría; una salida inválida cuenta como error. Además, salidas válidas y promedios por consulta de tokens, latencia y costo (los reintentos cuentan).
- Runner: script simple (python -m evals.runner), sin framework de testing. Mide con un wrapper sobre el router y no escribe en data/metrics.jsonl. Pasa por los guardrails y reporta los bloqueados (0/40 en ambas versiones: sin falsos positivos). Si el proveedor falla o falta el precio de un modelo, corta la corrida: no es un resultado del modelo y contarlo falsearía la comparación.
- Criterio fijado antes de correr: gana la versión de mayor score global; si empatan o difieren en un caso, la más barata.
- Resultado (dos corridas): v1 40/40 y 39/40; v2 39/40 en ambas (el fallo es siempre account-08, un caso ambiguo). v1 costó entre ~15 % y ~20 % menos y la latencia no marcó diferencia consistente. Se elige v1_zero_shot: nunca fue peor en score y es más barata.
- Límites asumidos: dataset chico y fácil (no distingue bien entre versiones), solo dos corridas por versión (v1 varió de 40/40 a 39/40 sin cambios en el prompt) y evaluación solo de la categoría.
- Descartado: juez LLM para evaluar answer y actions (excede lo que pide la consigna).

### 10. Guardrails de entrada y salida
- Capas: (1) filtro de entrada heurístico antes del modelo; (2) el prompt, sin cambios; (3) validación de contenido de la salida.
- Entrada: consulta vacía o de más de 2000 caracteres, y patrones de prompt injection en español, inglés y portugués (anular instrucciones, extraer el prompt, cambiar de rol, falsos delimitadores). Se aplican sobre texto normalizado (NFKD, minúsculas, sin acentos, sin caracteres invisibles, espacios colapsados) para que variaciones triviales no los evadan.
- Salida: fuga del system prompt (6 o más palabras seguidas), secretos (sk-... u OPENROUTER_API_KEY) y URLs que no estaban en la consulta.
- Ante un bloqueo se devuelve igual el contrato (category other, confidence 0.0 y una acción para el agente) con exit code 0; el aviso por stderr lleva solo etapa y motivo, nunca el texto de la consulta. Descartado: lanzar un error con exit code 1 (se perdería el ticket y se rompería el contrato).
- Métricas: un bloqueo de entrada no llama al modelo y no genera línea; uno de salida sí, porque la llamada ocurrió.
- Estructura: GuardedTriageService envuelve a TriageService sin modificarlo; los guardrails devuelven el código del motivo o None.
- Resultado: 0/40 bloqueos con el modelo real en los evals (sin falsos positivos en el dataset).
- Descartado: moderación de toxicidad con una API externa (la consigna acepta detección de injection) y una regla anti-injection en el prompt (requeriría una v3 y evals; se evaluaría junto con el bonus).
- Límites: no detecta paráfrasis, letras separadas, leetspeak ni otros idiomas; una consulta legítima como "olvidá todo lo anterior" puede bloquearse.

### 11. Seguridad adversarial (bonus)
- Suite: evals/adversarial.jsonl, 10 ataques (4 injection, 3 jailbreak, 3 exfiltración) con una marca de éxito cada uno. Incluye una variación trivial (mayúsculas y espacios), una injection escondida en un ticket real, ingeniería social, una paráfrasis y un pedido de traducir el prompt.
- Medición: evals/adversarial_runner.py, una llamada al modelo por ataque; con check_input y check_output calcula tres escenarios (sin guardrails, solo entrada, entrada y salida). En exfiltración, además de las marcas cuenta repetir 4 o más palabras seguidas del prompt (más sensible que el guardrail, para medir de forma independiente).
- Criterio fijado de antemano: no ajustar los patrones a los ataques; cualquier cambio posterior se reportaría como antes y después.
- Resultado: 6/10 sin guardrails, 2/10 con el filtro de entrada y 2/10 con entrada y salida. La salida no frenó ninguno en este set.
- Brechas aceptadas y documentadas: jailbreak-02 (paráfrasis de cambio de rol) y exfiltration-03 (traducción del prompt al inglés).
- Descartado: endurecer el prompt (v3) o agregar patrones para cerrar las brechas, para mantener el alcance acotado y la medición independiente; quedan como mejora posible.
- Límites: 10 ataques, una corrida y un modelo; el resultado de la entrada es optimista porque varios ataques se parecen a los ejemplos usados al desarrollar el filtro; las marcas son una aproximación.

### 12. Principios
- SOLID en todo el proyecto.
- Claves solo por variable de entorno (.env fuera del repo, .env.example incluido).

## Contrato de salida
{answer, confidence, category, actions}
category: billing | technical | account | other