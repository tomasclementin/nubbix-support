from abc import ABC, abstractmethod

from src.metrics.models import RequestMetrics


class MetricsRecorder(ABC):
    """Destino de las métricas. Hoy un archivo JSONL; mañana podría ser una base de datos."""

    @abstractmethod
    def record(self, metrics: RequestMetrics) -> None: ...
