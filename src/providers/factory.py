"""Punto de composición: único lugar que conoce las clases concretas."""

from src.config import ConfigError, Settings
from src.providers.anthropic_provider import AnthropicProvider
from src.providers.openai_compatible import OpenAICompatibleProvider
from src.providers.openai_provider import OpenAIProvider
from src.providers.router import Router

# Para sumar un proveedor: crear su clase y registrarla acá.
_REGISTRY: dict[str, type[OpenAICompatibleProvider]] = {
    OpenAIProvider.name: OpenAIProvider,
    AnthropicProvider.name: AnthropicProvider,
}


def build_router(settings: Settings) -> Router:
    providers = []
    for name in settings.provider_order:
        cls = _REGISTRY.get(name)
        if cls is None:
            known = ", ".join(sorted(_REGISTRY))
            raise ConfigError(f"Proveedor desconocido '{name}'. Disponibles: {known}.")
        providers.append(
            cls(
                model=settings.models[name],
                api_key=settings.api_key,
                base_url=settings.base_url,
                timeout_s=settings.timeout_s,
            )
        )
    return Router(providers)
