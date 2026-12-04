"""Estimación de costo en USD a partir de una tabla de precios por modelo."""

import json
import logging
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from src.config import ConfigError
from src.providers.models import LLMResponse

logger = logging.getLogger(__name__)


class CostEstimator(ABC):
    @abstractmethod
    def estimate(self, response: LLMResponse) -> float | None:
        """Costo estimado en USD, o None si no se puede estimar."""


@dataclass(frozen=True, slots=True)
class ModelPrice:
    prompt_per_million: float
    completion_per_million: float


class PricingTable(CostEstimator):
    def __init__(self, prices: Mapping[str, ModelPrice]) -> None:
        self._prices = dict(prices)
        self._warned: set[str] = set()

    @classmethod
    def from_json(cls, path: Path | str) -> "PricingTable":
        path = Path(path)
        if not path.exists():
            logger.warning("No existe %s: el costo se registrará como null.", path)
            return cls({})
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigError(f"{path} no es un JSON válido: {exc}") from exc

        prices: dict[str, ModelPrice] = {}
        for model, entry in data.items():
            if model.startswith("_"):  # claves de metadatos, p. ej. "_meta"
                continue
            try:
                prices[model] = ModelPrice(
                    float(entry["prompt_per_million"]),
                    float(entry["completion_per_million"]),
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise ConfigError(
                    f"Entrada de precios inválida para '{model}' en {path}."
                ) from exc
        return cls(prices)

    def estimate(self, response: LLMResponse) -> float | None:
        price = self._prices.get(response.model)
        if price is None:
            if response.model not in self._warned:
                self._warned.add(response.model)
                logger.warning(
                    "Sin precio para el modelo '%s'; costo = null.", response.model
                )
            return None
        return (
            response.prompt_tokens * price.prompt_per_million
            + response.completion_tokens * price.completion_per_million
        ) / 1_000_000
