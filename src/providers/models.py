"""Tipos de datos compartidos por todos los proveedores."""

from dataclasses import dataclass
from typing import Literal

Role = Literal["system", "user", "assistant"]


@dataclass(frozen=True, slots=True)
class Message:
    role: Role
    content: str


@dataclass(frozen=True, slots=True)
class LLMResponse:
    """Respuesta normalizada: texto + datos de uso para métricas.

    El costo en USD no se calcula acá: depende de una tabla de precios y es
    responsabilidad del módulo de métricas.
    """

    text: str
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens
