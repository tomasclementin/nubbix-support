"""Contrato común que todo proveedor (y el router) debe cumplir."""

from abc import ABC, abstractmethod
from collections.abc import Sequence

from src.providers.models import LLMResponse, Message


class Provider(ABC):
    """Interfaz mínima: completar una conversación.

    Es deliberadamente genérica (no sabe de tickets ni de resúmenes). La lógica
    de negocio vive en capas superiores que dependen de esta abstracción.

    Contrato:
    - Devuelve siempre un LLMResponse.
    - Ante cualquier falla lanza una subclase de ProviderError; nunca deja
      escapar excepciones propias del SDK.
    """

    #: Identificador corto del proveedor (se usa en logs y métricas).
    name: str

    @abstractmethod
    def complete(
        self,
        messages: Sequence[Message],
        *,
        temperature: float = 0.0,
        max_tokens: int = 1000,
    ) -> LLMResponse: ...
