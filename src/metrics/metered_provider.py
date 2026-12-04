"""Decorador que mide cada request y la registra, sin tocar a los proveedores."""

import logging
import time
from collections.abc import Sequence

from src.metrics.models import RequestMetrics, utc_now_iso
from src.metrics.pricing import CostEstimator
from src.metrics.recorder import MetricsRecorder
from src.providers.base import Provider
from src.providers.errors import ProviderError
from src.providers.models import LLMResponse, Message

logger = logging.getLogger(__name__)


class MeteredProvider(Provider):
    """Envuelve a cualquier Provider (normalmente el Router).

    Al envolver al router, request_latency_s incluye el tiempo de los fallbacks.
    Un fallo al registrar métricas nunca rompe la request.
    """

    def __init__(
        self, inner: Provider, recorder: MetricsRecorder, cost_estimator: CostEstimator
    ) -> None:
        self._inner = inner
        self._recorder = recorder
        self._cost_estimator = cost_estimator
        self.name = inner.name

    def complete(
        self,
        messages: Sequence[Message],
        *,
        temperature: float = 0.0,
        max_tokens: int = 1000,
    ) -> LLMResponse:
        timestamp = utc_now_iso()
        start = time.perf_counter()
        try:
            response = self._inner.complete(
                messages, temperature=temperature, max_tokens=max_tokens
            )
        except ProviderError as exc:
            self._safe_record(
                lambda: RequestMetrics.from_error(
                    exc,
                    timestamp=timestamp,
                    request_latency_s=time.perf_counter() - start,
                )
            )
            raise

        elapsed = time.perf_counter() - start
        self._safe_record(
            lambda: RequestMetrics.from_response(
                response,
                timestamp=timestamp,
                request_latency_s=elapsed,
                cost_usd=self._cost_estimator.estimate(response),
            )
        )
        return response

    def _safe_record(self, build_metrics) -> None:
        try:
            self._recorder.record(build_metrics())
        except Exception:
            logger.exception(
                "No se pudo registrar la métrica; la request no se ve afectada."
            )
