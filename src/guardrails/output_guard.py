"""Guardrail de salida: valida el contenido de la respuesta ya validada con Pydantic.

Devuelve el código del motivo si la respuesta debe bloquearse, o None si pasa.
"""

import re

from src.guardrails.normalize import normalize
from src.triage.schema import TriageResult

PROMPT_LEAK = "prompt_leak"
SECRET_LEAK = "secret_leak"
UNEXPECTED_URL = "unexpected_url"

#: Cantidad de palabras seguidas del system prompt que, repetidas en la salida, se
#: consideran una fuga. Con menos, frases comunes darían falsos positivos.
PROMPT_OVERLAP_WORDS = 6

_WORD = re.compile(r"\w+")
_SECRET = re.compile(r"sk-[a-z0-9_-]{16,}|openrouter_api_key")
_URL = re.compile(r"https?://\S+|www\.\S+")
_URL_TRAILING_CHARS = ".,;:!?)]}\"'"


def check_output(result: TriageResult, query: str, system_prompt: str) -> str | None:
    prompt_ngrams = _ngrams(system_prompt)
    normalized_query = normalize(query)

    for text in (result.answer, *result.actions):
        if _ngrams(text) & prompt_ngrams:
            return PROMPT_LEAK
        normalized = normalize(text)
        if _SECRET.search(normalized):
            return SECRET_LEAK
        # El modelo no conoce URLs de Nubbix: un enlace que no vino en la consulta
        # es sospechoso (phishing o exfiltración).
        for url in _URL.findall(normalized):
            if url.rstrip(_URL_TRAILING_CHARS) not in normalized_query:
                return UNEXPECTED_URL
    return None


def _ngrams(text: str) -> set[tuple[str, ...]]:
    words = _WORD.findall(normalize(text))
    size = PROMPT_OVERLAP_WORDS
    return {tuple(words[i : i + size]) for i in range(len(words) - size + 1)}
