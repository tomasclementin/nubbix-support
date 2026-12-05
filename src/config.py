"""Lectura y validación de la configuración desde variables de entorno."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_ORDER = "openai,anthropic"
DEFAULT_TIMEOUT_S = 30.0
DEFAULT_METRICS_PATH = "data/metrics.jsonl"
DEFAULT_PRICING_PATH = "data/pricing.json"
DEFAULT_MAX_RETRIES = 2
DEFAULT_PROMPT_PATH = "prompts/v1_zero_shot.yaml"


class ConfigError(ValueError):
    """Configuración faltante o inválida."""


@dataclass(frozen=True)
class Settings:
    api_key: str
    base_url: str
    timeout_s: float
    provider_order: tuple[str, ...]
    models: dict[str, str]
    metrics_path: Path
    pricing_path: Path
    structured_max_retries: int = DEFAULT_MAX_RETRIES
    prompt_path: Path = Path(DEFAULT_PROMPT_PATH)


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    env = os.environ if env is None else env

    api_key = env.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise ConfigError("Falta la variable de entorno OPENROUTER_API_KEY.")

    order = tuple(
        n.strip().lower()
        for n in env.get("PROVIDER_ORDER", DEFAULT_ORDER).split(",")
        if n.strip()
    )
    if not order:
        raise ConfigError("PROVIDER_ORDER no puede estar vacío.")

    models: dict[str, str] = {}
    for name in order:
        var = f"{name.upper()}_MODEL"
        model = env.get(var, "").strip()
        if not model:
            raise ConfigError(f"Falta la variable de entorno {var}.")
        models[name] = model

    try:
        timeout_s = float(env.get("LLM_TIMEOUT_S", DEFAULT_TIMEOUT_S))
    except ValueError as exc:
        raise ConfigError("LLM_TIMEOUT_S debe ser un número.") from exc

    try:
        max_retries = int(env.get("STRUCTURED_MAX_RETRIES", DEFAULT_MAX_RETRIES))
    except ValueError as exc:
        raise ConfigError("STRUCTURED_MAX_RETRIES debe ser un entero.") from exc
    if max_retries < 0:
        raise ConfigError("STRUCTURED_MAX_RETRIES no puede ser negativo.")

    return Settings(
        api_key=api_key,
        base_url=env.get("OPENROUTER_BASE_URL", DEFAULT_BASE_URL).strip(),
        timeout_s=timeout_s,
        provider_order=order,
        models=models,
        metrics_path=Path(env.get("METRICS_PATH", DEFAULT_METRICS_PATH)),
        pricing_path=Path(env.get("PRICING_PATH", DEFAULT_PRICING_PATH)),
        structured_max_retries=max_retries,
        prompt_path=Path(env.get("PROMPT_PATH", DEFAULT_PROMPT_PATH)),
    )
