"""Punto de composición: arma el proveedor listo para usar (router + métricas)."""

from src.config import Settings, load_settings
from src.metrics.jsonl_recorder import JsonlMetricsRecorder
from src.metrics.metered_provider import MeteredProvider
from src.metrics.pricing import PricingTable
from src.providers.base import Provider
from src.providers.factory import build_router
from src.triage.guarded import GuardedTriageService
from src.triage.prompts import load_prompt
from src.triage.service import TriageService


def build_provider(settings: Settings | None = None) -> Provider:
    settings = settings or load_settings()
    return MeteredProvider(
        inner=build_router(settings),
        recorder=JsonlMetricsRecorder(settings.metrics_path),
        cost_estimator=PricingTable.from_json(settings.pricing_path),
    )


def build_triage_service(settings: Settings | None = None) -> GuardedTriageService:
    settings = settings or load_settings()
    prompt = load_prompt(settings.prompt_path)
    service = TriageService(
        build_provider(settings), prompt, max_retries=settings.structured_max_retries
    )
    return GuardedTriageService(service, prompt.system)
