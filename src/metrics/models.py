"""Registro de métricas de una request."""

from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from src.providers.errors import ProviderError
from src.providers.models import LLMResponse


def utc_now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


@dataclass(frozen=True, slots=True)
class RequestMetrics:
    """Una línea de data/metrics.jsonl.

    - latency_s: duración de la llamada que respondió (sin contar intentos fallidos).
    - request_latency_s: duración total de la request, incluidos los fallbacks.
    - cost_usd: estimación según la tabla de precios; None si el modelo no está en ella.
    """

    timestamp: str
    status: str  # "ok" | "error"
    provider: str | None
    model: str | None
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_s: float | None
    request_latency_s: float
    cost_usd: float | None
    error_type: str | None

    @classmethod
    def from_response(
        cls,
        response: LLMResponse,
        *,
        timestamp: str,
        request_latency_s: float,
        cost_usd: float | None,
    ) -> "RequestMetrics":
        return cls(
            timestamp=timestamp,
            status="ok",
            provider=response.provider,
            model=response.model,
            prompt_tokens=response.prompt_tokens,
            completion_tokens=response.completion_tokens,
            total_tokens=response.total_tokens,
            latency_s=round(response.latency_s, 4),
            request_latency_s=round(request_latency_s, 4),
            cost_usd=None if cost_usd is None else round(cost_usd, 8),
            error_type=None,
        )

    @classmethod
    def from_error(
        cls, exc: ProviderError, *, timestamp: str, request_latency_s: float
    ) -> "RequestMetrics":
        return cls(
            timestamp=timestamp,
            status="error",
            provider=exc.provider,
            model=None,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            latency_s=None,
            request_latency_s=round(request_latency_s, 4),
            cost_usd=None,
            error_type=type(exc).__name__,
        )

    def to_dict(self) -> dict:
        return asdict(self)
