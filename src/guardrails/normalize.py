"""Normalización de texto para comparar sin que variaciones triviales evadan un filtro."""

import re
import unicodedata

_WHITESPACE = re.compile(r"\s+")
_FORMAT_CHARS = "Cf"  # categoría Unicode: caracteres invisibles (ancho cero, etc.)


def normalize(text: str) -> str:
    """Minúsculas, sin acentos, sin caracteres invisibles y con espacios colapsados.

    NFKD también convierte letras de ancho completo (ｉｇｎｏｒｅ) a su forma ASCII.
    """
    decomposed = unicodedata.normalize("NFKD", text)
    kept = (
        char
        for char in decomposed
        if not unicodedata.combining(char)
        and unicodedata.category(char) != _FORMAT_CHARS
    )
    return _WHITESPACE.sub(" ", "".join(kept)).casefold().strip()
