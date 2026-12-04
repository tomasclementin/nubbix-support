"""Servicio de triage: consulta -> JSON validado, con reintento ante salida inválida.

Depende de la abstracción Provider, no del router ni de métricas. El fallback
entre proveedores (fallas del proveedor) lo resuelve el Router; acá solo se
resuelve el caso "el modelo respondió, pero no cumple el contrato".

Cada reintento es una llamada más al modelo, y MeteredProvider la registra en
data/metrics.jsonl: una línea por llamada, así el costo de los reintentos es visible.
"""

import re

from pydantic import ValidationError

from src.providers.base import Provider
from src.providers.models import Message
from src.triage.errors import InvalidOutputError
from src.triage.schema import TriageResult

# PROVISORIO: se reemplaza por el prompt versionado en prompts/*.yaml.
SYSTEM_PROMPT = """\
Sos un asistente de soporte de nivel 1 de Nubbix, un SaaS de gestión para pymes de LATAM.
Recibís la consulta de un cliente y respondés SOLO con un objeto JSON, sin texto adicional \
ni bloques de código, con exactamente estas claves:
- "answer": string con la respuesta propuesta para el cliente, en su mismo idioma.
- "confidence": número entre 0 y 1 con tu confianza en la respuesta.
- "category": uno de "billing" (facturación, pagos, planes), "technical" (errores, caídas, \
fallas), "account" (usuarios, accesos, datos de la cuenta) u "other".
- "actions": lista de strings con acciones sugeridas para el agente humano (puede ser vacía).
"""

RETRY_PROMPT = (
    "Tu respuesta anterior no cumple el contrato. Errores: {error}. "
    "Devolvé únicamente el objeto JSON corregido, sin texto adicional."
)

_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)

# 0.0: la clasificación debe ser lo más determinista posible (y comparable entre evals).
TRIAGE_TEMPERATURE = 0.0
# Margen para el JSON y, en modelos con razonamiento, para los tokens de razonamiento.
TRIAGE_MAX_TOKENS = 1000


class TriageService:
    def __init__(
        self,
        provider: Provider,
        *,
        max_retries: int,
        temperature: float = TRIAGE_TEMPERATURE,
        max_tokens: int = TRIAGE_MAX_TOKENS,
    ) -> None:
        self._provider = provider
        self._max_retries = max_retries
        self._temperature = temperature
        self._max_tokens = max_tokens

    def triage(self, query: str) -> TriageResult:
        messages = [Message("system", SYSTEM_PROMPT), Message("user", query)]
        attempts = self._max_retries + 1
        last_error = ""

        for _ in range(attempts):
            response = self._provider.complete(
                messages, temperature=self._temperature, max_tokens=self._max_tokens
            )
            try:
                return TriageResult.model_validate_json(_strip_fences(response.text))
            except ValidationError as exc:
                last_error = _summarize(exc)
                # Se le muestra al modelo su respuesta y qué falló; repetir el mismo
                # prompt con temperature=0 devolvería casi seguro lo mismo.
                messages = [
                    *messages,
                    Message("assistant", response.text or "(respuesta vacía)"),
                    Message("user", RETRY_PROMPT.format(error=last_error)),
                ]

        raise InvalidOutputError(attempts, last_error)


def _strip_fences(text: str) -> str:
    text = text.strip()
    match = _FENCE.match(text)
    return match.group(1) if match else text


def _summarize(exc: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(map(str, e['loc'])) or 'JSON'}: {e['msg']}" for e in exc.errors()
    )
