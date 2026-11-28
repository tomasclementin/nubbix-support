from src.providers.openai_compatible import OpenAICompatibleProvider


class OpenAIProvider(OpenAICompatibleProvider):
    """Modelos de OpenAI (vía el endpoint configurado)."""

    name = "openai"
