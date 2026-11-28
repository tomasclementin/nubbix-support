from src.providers.openai_compatible import OpenAICompatibleProvider


class AnthropicProvider(OpenAICompatibleProvider):
    """Modelos de Anthropic (vía el endpoint configurado).

    Hoy se accede por la API compatible de OpenRouter. Para usar el SDK nativo
    de Anthropic se reemplaza esta clase por una que implemente Provider
    directamente; nada más cambia.
    """

    name = "anthropic"
