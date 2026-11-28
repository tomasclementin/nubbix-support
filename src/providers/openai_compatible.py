"""Base para proveedores accesibles con el SDK de OpenAI (API chat/completions).

OpenRouter expone esa misma API, por lo que con una sola key se llega a modelos
de OpenAI y de Anthropic. Esta clase concentra lo que es común (llamada, medición
de latencia, traducción de errores) y las subclases solo declaran su identidad.
Si un proveedor necesitara un SDK distinto, basta con implementar Provider
directamente en su propio archivo.
"""

import time
from typing import cast

import openai
from openai import OpenAI
from openai.types.chat import ChatCompletionMessageParam

from src.providers.base import Provider
from src.providers.errors import (
    AuthenticationError,
    InvalidRequestError,
    ProviderError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    QuotaExceededError,
    RateLimitError,
)
from src.providers.models import LLMResponse, Message

QUOTA_EXCEEDED_ERROR_CODE = 402
AUTHENTICATION_ERROR_CODE = (401, 403)
PROVIDER_TIMEOUT_ERROR_CODE = 408
PROVIDER_UNAVAILABLE_ERROR_CODE = 500


class OpenAICompatibleProvider(Provider):
    def __init__(
        self,
        *,
        model: str,
        api_key: str,
        base_url: str,
        timeout_s: float = 30.0,
        client: OpenAI | None = None,
    ) -> None:
        self.model = model
        # max_retries=0: los reintentos/fallback los decide el router, y así la
        # latencia medida es la de una sola llamada.
        self._client = client or OpenAI(
            api_key=api_key, base_url=base_url, timeout=timeout_s, max_retries=0
        )

    def complete(
        self,
        messages: list[Message] | tuple[Message, ...],
        *,
        temperature: float = 0.0,
        max_tokens: int = 1000,
    ) -> LLMResponse:
        payload = cast(
            list[ChatCompletionMessageParam],
            [{"role": m.role, "content": m.content} for m in messages],
        )

        start = time.perf_counter()
        try:
            completion = self._client.chat.completions.create(
                model=self.model,
                messages=payload,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except openai.OpenAIError as exc:
            raise self._translate_error(exc) from exc
        latency_s = time.perf_counter() - start

        if not completion.choices:
            raise ProviderUnavailableError(
                f"[{self.name}] respuesta sin contenido", provider=self.name
            )

        usage = completion.usage
        return LLMResponse(
            text=completion.choices[0].message.content or "",
            provider=self.name,
            model=self.model,
            prompt_tokens=usage.prompt_tokens if usage else 0,
            completion_tokens=usage.completion_tokens if usage else 0,
            latency_s=latency_s,
        )

    def _translate_error(self, exc: openai.OpenAIError) -> ProviderError:
        msg = f"[{self.name}] {exc}"
        kw = {"provider": self.name}

        # APITimeoutError hereda de APIConnectionError: va primero.
        if isinstance(exc, openai.APITimeoutError):
            return ProviderTimeoutError(msg, **kw)
        if isinstance(exc, openai.APIConnectionError):
            return ProviderUnavailableError(msg, **kw)

        if isinstance(exc, openai.RateLimitError):
            # OpenAI usa 429 también para "sin cuota"; se distingue por el código.
            if getattr(exc, "code", None) == "insufficient_quota":
                return QuotaExceededError(msg, **kw)
            return RateLimitError(msg, **kw)

        if isinstance(exc, openai.APIStatusError):
            status = exc.status_code
            if (
                status == QUOTA_EXCEEDED_ERROR_CODE
            ):  # OpenRouter: créditos insuficientes
                return QuotaExceededError(msg, **kw)
            if status in AUTHENTICATION_ERROR_CODE:
                return AuthenticationError(msg, **kw)
            if status == PROVIDER_TIMEOUT_ERROR_CODE:
                return ProviderTimeoutError(msg, **kw)
            if status >= PROVIDER_UNAVAILABLE_ERROR_CODE:
                return ProviderUnavailableError(msg, **kw)
            return InvalidRequestError(msg, **kw)

        return ProviderUnavailableError(msg, **kw)
