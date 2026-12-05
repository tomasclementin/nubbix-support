"""Servicio de triage: consulta -> JSON validado, con reintento ante salida inválida.

Depende de la abstracción Provider, no del router ni de métricas. El fallback
entre proveedores (fallas del proveedor) lo resuelve el Router; acá solo se
resuelve el caso "el modelo respondió, pero no cumple el contrato".

Cada reintento es una llamada más al modelo, y MeteredProvider la registra en
data/metrics.jsonl: una línea por llamada, así el costo de los reintentos es visible.
El texto de los prompts vive en prompts/*.yaml, no en el código.
"""

import re

from pydantic import ValidationError

from src.providers.base import Provider
from src.providers.models import Message
from src.triage.errors import InvalidOutputError
from src.triage.prompts import ERROR_PLACEHOLDER, PromptSpec
from src.triage.schema import TriageResult

# 0.0: la clasificación debe ser lo más determinista posible (y comparable entre evals).
TRIAGE_TEMPERATURE = 0.0
# Margen para el JSON y, en modelos con razonamiento, para los tokens de razonamiento.
TRIAGE_MAX_TOKENS = 1000

_FENCE = re.compile(r"^```(?:json)?\s*(?P<json>.*?)\s*```$", re.DOTALL | re.IGNORECASE)


class TriageService:
    def __init__(
        self,
        provider: Provider,
        prompt: PromptSpec,
        *,
        max_retries: int,
        temperature: float = TRIAGE_TEMPERATURE,
        max_tokens: int = TRIAGE_MAX_TOKENS,
    ) -> None:
        self._provider = provider
        self._prompt = prompt
        self._max_retries = max_retries
        self._temperature = temperature
        self._max_tokens = max_tokens

    def triage(self, query: str) -> TriageResult:
        messages = self._build_messages(query)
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
                    Message(
                        "user",
                        self._prompt.retry.replace(ERROR_PLACEHOLDER, last_error),
                    ),
                ]

        raise InvalidOutputError(attempts, last_error)

    def _build_messages(self, query: str) -> list[Message]:
        messages = [Message("system", self._prompt.system)]
        for example in self._prompt.examples:
            messages.append(Message("user", example.user))
            messages.append(Message("assistant", example.assistant))
        messages.append(Message("user", query))
        return messages


def _strip_fences(text: str) -> str:
    text = text.strip()
    match = _FENCE.match(text)
    return match.group("json") if match else text


def _summarize(exc: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(map(str, e['loc'])) or 'JSON'}: {e['msg']}" for e in exc.errors()
    )
