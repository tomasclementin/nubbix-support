"""Runner de evals: python -m evals.runner [prompts/v1_zero_shot.yaml ...].

Corre el dataset contra cada prompt (por defecto, todos los de prompts/), pasando por
los guardrails, y reporta:
- accuracy de "category" global y por categoría (una salida inválida o una consulta
  bloqueada cuentan como error);
- salidas válidas (las que no terminaron en InvalidOutputError) y consultas bloqueadas;
- promedios por consulta de tokens, latencia y costo (los reintentos cuentan).

No escribe en data/metrics.jsonl: usa el router directo y mide cada respuesta acá.
"""

import argparse
import json
import sys
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import get_args

from dotenv import load_dotenv

from src.config import ConfigError, load_settings
from src.metrics.pricing import CostEstimator, PricingTable
from src.providers.base import Provider
from src.providers.errors import ProviderError
from src.providers.factory import build_router
from src.providers.models import LLMResponse, Message
from src.triage.errors import InvalidOutputError
from src.triage.guarded import GuardedTriageService
from src.triage.prompts import PromptSpec, load_prompt
from src.triage.schema import Category
from src.triage.service import TriageService

DEFAULT_DATASET = Path("evals/dataset.jsonl")
PROMPTS_DIR = Path("prompts")
CATEGORIES: tuple[str, ...] = get_args(Category)

STATUS_OK = "ok"
STATUS_INVALID = "invalid"  # el modelo no respetó el contrato tras los reintentos
STATUS_BLOCKED = "blocked"  # lo frenó un guardrail


@dataclass(frozen=True)
class Case:
    id: str
    query: str
    category: str


@dataclass(frozen=True)
class CaseResult:
    case: Case
    status: str
    predicted: str | None  # solo si status == STATUS_OK
    block: str | None  # descripción del bloqueo, si lo hubo
    prompt_tokens: int
    completion_tokens: int
    latency_s: float
    cost_usd: float

    @property
    def valid(self) -> bool:
        return self.status != STATUS_INVALID

    @property
    def blocked(self) -> bool:
        return self.status == STATUS_BLOCKED

    @property
    def correct(self) -> bool:
        return self.status == STATUS_OK and self.predicted == self.case.category

    @property
    def predicted_label(self) -> str:
        if self.status == STATUS_INVALID:
            return "salida inválida"
        if self.status == STATUS_BLOCKED:
            return f"bloqueada por {self.block}"
        return str(self.predicted)


class _UsageCollector(Provider):
    """Envuelve al proveedor y acumula el uso de cada llamada (incluye reintentos)."""

    name = "usage-collector"

    def __init__(self, inner: Provider, estimator: CostEstimator) -> None:
        self._inner = inner
        self._estimator = estimator
        self.responses: list[LLMResponse] = []
        self.cost_usd = 0.0

    def reset(self) -> None:
        self.responses = []
        self.cost_usd = 0.0

    def complete(
        self, messages: Sequence[Message], *, temperature: float, max_tokens: int
    ) -> LLMResponse:
        response = self._inner.complete(
            messages, temperature=temperature, max_tokens=max_tokens
        )
        self.responses.append(response)
        cost = self._estimator.estimate(response)
        if cost is None:
            raise ConfigError(
                f"No hay precio para el modelo '{response.model}' en el archivo de precios."
            )
        self.cost_usd += cost
        return response


def load_dataset(path: Path) -> list[Case]:
    cases: list[Case] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ConfigError(f"No se pudo leer el dataset '{path}': {exc}") from exc
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
            case = Case(id=raw["id"], query=raw["query"], category=raw["category"])
        except (json.JSONDecodeError, KeyError) as exc:
            raise ConfigError(f"{path}:{number}: línea inválida ({exc})") from exc
        if case.category not in CATEGORIES:
            raise ConfigError(
                f"{path}:{number}: categoría desconocida '{case.category}'"
            )
        cases.append(case)
    if not cases:
        raise ConfigError(f"El dataset '{path}' está vacío.")
    return cases


def evaluate_prompt(
    prompt: PromptSpec,
    cases: Sequence[Case],
    provider: Provider,
    estimator: CostEstimator,
    *,
    max_retries: int,
) -> list[CaseResult]:
    collector = _UsageCollector(provider, estimator)
    service = GuardedTriageService(
        TriageService(collector, prompt, max_retries=max_retries), prompt.system
    )
    results: list[CaseResult] = []
    for index, case in enumerate(cases, start=1):
        print(f"[{prompt.name}] caso {index}/{len(cases)}", file=sys.stderr)
        collector.reset()
        predicted: str | None = None
        block: str | None = None
        try:
            outcome = service.triage(case.query)
        except InvalidOutputError:
            status = STATUS_INVALID
        else:
            if outcome.block:
                status, block = STATUS_BLOCKED, str(outcome.block)
            else:
                status, predicted = STATUS_OK, outcome.result.category
        results.append(
            CaseResult(
                case=case,
                status=status,
                predicted=predicted,
                block=block,
                prompt_tokens=sum(r.prompt_tokens for r in collector.responses),
                completion_tokens=sum(r.completion_tokens for r in collector.responses),
                latency_s=sum(r.latency_s for r in collector.responses),
                cost_usd=collector.cost_usd,
            )
        )
    return results


def _score(results: Sequence[CaseResult]) -> str:
    correct = sum(r.correct for r in results)
    return f"{correct / len(results):.1%} ({correct}/{len(results)})"


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def format_report(reports: dict[str, list[CaseResult]]) -> str:
    names = list(reports)
    lines = [
        "## Resumen por prompt",
        "",
        "| Prompt | Score global | Salida válida | Bloqueados | Tokens prompt (prom.) "
        "| Tokens completion (prom.) | Latencia s (prom.) | Costo USD (prom.) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, results in reports.items():
        valid = sum(r.valid for r in results)
        blocked = sum(r.blocked for r in results)
        lines.append(
            f"| {name} | {_score(results)} | {valid}/{len(results)} "
            f"| {blocked}/{len(results)} "
            f"| {_mean([r.prompt_tokens for r in results]):.0f} "
            f"| {_mean([r.completion_tokens for r in results]):.0f} "
            f"| {_mean([r.latency_s for r in results]):.2f} "
            f"| {_mean([r.cost_usd for r in results]):.6f} |"
        )

    lines += [
        "",
        "## Score por categoría",
        "",
        "| Categoría | " + " | ".join(names) + " |",
    ]
    lines.append("|---|" + "---|" * len(names))
    for category in CATEGORIES:
        cells = []
        for name in names:
            subset = [r for r in reports[name] if r.case.category == category]
            cells.append(_score(subset))
        lines.append(f"| {category} | " + " | ".join(cells) + " |")

    lines += ["", "## Casos fallados"]
    for name, results in reports.items():
        failed = [r for r in results if not r.correct]
        lines += ["", f"**{name}**: {len(failed)} fallado(s)"]
        by_expected: dict[str, list[str]] = defaultdict(list)
        for r in failed:
            by_expected[r.case.category].append(
                f"- `{r.case.id}`: esperada `{r.case.category}`, "
                f"predicha `{r.predicted_label}`: {r.case.query}"
            )
        for category in CATEGORIES:
            lines += by_expected.get(category, [])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m evals.runner",
        description="Evalúa uno o más prompts contra el dataset.",
    )
    parser.add_argument(
        "prompts",
        nargs="*",
        type=Path,
        help="YAML a evaluar (default: todos los de prompts/).",
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    args = parser.parse_args(argv)

    load_dotenv()
    try:
        settings = load_settings()
        prompt_paths = args.prompts or sorted(PROMPTS_DIR.glob("*.yaml"))
        if not prompt_paths:
            raise ConfigError(f"No hay prompts en '{PROMPTS_DIR}'.")
        prompts = [load_prompt(path) for path in prompt_paths]
        cases = load_dataset(args.dataset)
        provider = build_router(settings)
        estimator = PricingTable.from_json(settings.pricing_path)
        reports = {
            prompt.name: evaluate_prompt(
                prompt,
                cases,
                provider,
                estimator,
                max_retries=settings.structured_max_retries,
            )
            for prompt in prompts
        }
    except (ConfigError, ProviderError) as exc:
        # Una falla de infraestructura no es un resultado del modelo: se corta la corrida.
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(format_report(reports))
    return 0


if __name__ == "__main__":
    sys.exit(main())
