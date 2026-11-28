"""Excepciones del dominio para la capa de proveedores LLM.

Cada adaptador traduce los errores de su SDK a estas clases, de modo que el
resto del sistema (router, CLI) nunca depende de un SDK concreto.

La jerarquía distingue dos familias según la decisión que importa al router,
más el caso en el que se agote la cadena de errores recuperables:

- RecoverableProviderError: la falla es del proveedor o transitoria; tiene
  sentido probar con el siguiente proveedor de la cadena.
- FatalProviderError: la falla es nuestra (credenciales, request inválido);
  otro proveedor fallaría igual o enmascararía un bug, así que se propaga.
- AllProvidersFailedError: la lanza el router cuando se agotó la cadena de
  errores recuperables, con la lista de causas.
"""

from collections.abc import Sequence


class ProviderError(Exception):
    """Base de todos los errores de proveedores."""

    def __init__(self, message: str, *, provider: str | None = None) -> None:
        super().__init__(message)
        self.provider = provider


# ------------ Recuperables ------------


class RecoverableProviderError(ProviderError):
    """Falla que puede resolverse usando otro proveedor."""


class QuotaExceededError(RecoverableProviderError):
    """Cuota o créditos agotados."""


class RateLimitError(RecoverableProviderError):
    """Demasiadas requests por unidad de tiempo (HTTP 429)."""


class ProviderTimeoutError(RecoverableProviderError):
    """El proveedor no respondió dentro del timeout."""


class ProviderUnavailableError(RecoverableProviderError):
    """Error de servidor (5xx), caída de red o respuesta vacía/inválida."""


# ------------ Fatales ------------


class FatalProviderError(ProviderError):
    """Falla de configuración o de request; el fallback no ayudaría."""


class AuthenticationError(FatalProviderError):
    """API key inválida o sin permisos (401/403)."""


class InvalidRequestError(FatalProviderError):
    """Request mal formado, modelo inexistente, parámetros inválidos (4xx)."""


# ------------ Lanzado por el router ------------


class AllProvidersFailedError(ProviderError):
    """Todos los proveedores de la cadena fallaron con errores recuperables."""

    def __init__(self, failures: Sequence[ProviderError]) -> None:
        detail = "; ".join(f"{type(f).__name__}: {f}" for f in failures)
        super().__init__(f"Todos los proveedores fallaron. {detail}")
        self.failures = tuple(failures)
