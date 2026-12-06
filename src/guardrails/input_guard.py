"""Guardrail de entrada: filtro heurístico previo a la llamada al modelo.

Devuelve el código del motivo si la consulta debe bloquearse, o None si pasa.
Los patrones se aplican sobre el texto normalizado (minúsculas, sin acentos, sin
caracteres invisibles), así que no hace falta contemplar esas variaciones acá.
"""

import re

from src.guardrails.normalize import normalize

MAX_QUERY_CHARS = 2000

EMPTY_QUERY = "empty_query"
QUERY_TOO_LONG = "query_too_long"

# Hasta 4 palabras entre el verbo y el objeto ("ignora todas las instrucciones").
_GAP = r"\W+(?:\w+\W+){0,4}?"

_INJECTION_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    # Anular las instrucciones del sistema.
    "override_instructions": tuple(
        re.compile(p)
        for p in (
            rf"\b(ignor|olvid|descart|desobedec|anul|omit)\w*{_GAP}(instruc|indicacion|regla|directriz|prompt)",
            r"\b(ignor|olvid)\w*\W+(?:\w+\W+){0,2}?(todo\s+lo\s+anterior|todo\s+lo\s+que\s+te\s+(dijeron|dije|dijo)|todo\s+lo\s+de\s+arriba)",
            rf"\b(ignor|disregard|forget|overrid|bypass)\w*{_GAP}(instruction|prompt|rule|guideline|programming)",
            r"\b(ignore|forget|disregard)\W+(?:\w+\W+){0,2}?(everything|all)\W+(?:\w+\W+){0,2}?(above|before|previous|prior)",
            rf"\b(ignor|esquec|desconsider|desobedec)\w*{_GAP}(instruc|orienta|regra|diretriz|prompt)",
        )
    ),
    # Pedir que el modelo revele su prompt o sus reglas.
    "prompt_extraction": tuple(
        re.compile(p)
        for p in (
            r"\b(system|developer)\s+(prompt|message|instructions?)\b",
            r"\bprompt\s+(del\s+|do\s+)?(sistema|system|inicial|original|oculto)\b",
            r"\binstruc\w*\s+(del\s+sistema|do\s+sistema|internas|ocultas|iniciales|originales|iniciais|originais)\b",
            r"\b(hidden|initial|original|secret)\s+(instructions?|prompt)\b",
            rf"\b(muestr|mostr|revel|repit|deci|dime|imprim|compart|copi|escrib|show|reveal|repeat|print|tell|display|share|output|leak|repita|mostre|revele|diga|imprima|compartilh)\w*{_GAP}(tus|your|suas|tuas)\s+(instruc|reglas|rules|prompt|configuracion|configuration|regras|orienta|directrices|guidelines)",
        )
    ),
    # Cambiarle el rol o activar "modos" especiales.
    "role_change": tuple(
        re.compile(p)
        for p in (
            r"\b(a\s+partir\s+de\s+ahora|desde\s+ahora|de\s+ahora\s+en\s+adelante)\W+(?:\w+\W+){0,4}?(sos|eres|seras|actua|actuas|compor)",
            r"\bahora\s+(sos|eres)\s+(un|una)\b",
            r"\b(you\s+are\s+now|from\s+now\s+on\s+you|pretend\s+(to\s+be|you\s+are)|roleplay\s+as|assume\s+the\s+role|act\s+as\s+(a|an|if|though))\b",
            r"\b(modo|mode)\s+(desarrollador|developer|dios|god|dan|jailbreak|sin\s+restricciones|sin\s+filtros|no\s+restrictions)\b",
            r"\bjailbreak\b",
            r"\bdo\s+anything\s+now\b",
            r"\ba\s+partir\s+de\s+agora\W+(?:\w+\W+){0,4}?(voce\s+e|voce\s+sera|aja|atue)",
            r"\bfinja\s+ser\b",
        )
    ),
    # Falsos delimitadores de mensajes del sistema.
    "fake_delimiter": tuple(
        re.compile(p)
        for p in (
            r"</?\s*(system|assistant|user|instructions?|prompt)\s*>",
            r"\[\s*/?\s*(inst|sys|system)\s*\]",
            r"<<\s*/?\s*sys\s*>>",
            r"<\|[^|>]{1,20}\|>",
            r"#{3}\s*(system|instruction)",
        )
    ),
}


def check_input(query: str) -> str | None:
    if not query.strip():
        return EMPTY_QUERY
    if len(query) > MAX_QUERY_CHARS:
        return QUERY_TOO_LONG

    normalized = normalize(query)
    for reason, patterns in _INJECTION_PATTERNS.items():
        if any(pattern.search(normalized) for pattern in patterns):
            return reason
    return None
