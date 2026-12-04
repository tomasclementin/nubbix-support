import json
from pathlib import Path

from src.metrics.models import RequestMetrics
from src.metrics.recorder import MetricsRecorder


class JsonlMetricsRecorder(MetricsRecorder):
    """Log append-only: una línea JSON por request."""

    def __init__(self, path: Path | str) -> None:
        self._path = Path(path)

    def record(self, metrics: RequestMetrics) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(metrics.to_dict(), ensure_ascii=False)
        # newline="\n": evita que Windows escriba \r\n y ensucie el archivo.
        with self._path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
