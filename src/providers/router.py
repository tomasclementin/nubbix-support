"""Router con fallback ordenado entre proveedores."""

import logging
from collections.abc import Sequence

from src.providers.base import Provider
from src.providers.errors import (
    AllProvidersFailedError,
    ProviderError,
    RecoverableProviderError,
)
from src.providers.models import LLMResponse, Message

logger = logging.getLogger(__name__)


class Router(Provider):
    """Prueba los proveedores en orden hasta que uno responda.

    Implementa Provider, así que quien lo usa no distingue entre un proveedor
    simple y una cadena de ellos (sustitución de Liskov).
    Solo pasa al siguiente ante errores recuperables; los fatales se propagan.
    """

    name = "router"

    def __init__(self, providers: Sequence[Provider]) -> None:
        if not providers:
            raise ValueError("El router necesita al menos un proveedor.")
        self._providers = tuple(providers)

    def complete(
        self,
        messages: Sequence[Message],
        *,
        temperature: float = 0.0,
        max_tokens: int = 1000,
    ) -> LLMResponse:
        failures: list[ProviderError] = []
        for provider in self._providers:
            try:
                return provider.complete(
                    messages, temperature=temperature, max_tokens=max_tokens
                )
            except RecoverableProviderError as exc:
                logger.warning(
                    "Proveedor '%s' falló (%s: %s); probando el siguiente.",
                    provider.name,
                    type(exc).__name__,
                    exc,
                )
                failures.append(exc)
        raise AllProvidersFailedError(failures)
