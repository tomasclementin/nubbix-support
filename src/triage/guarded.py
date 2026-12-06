"""Triage con guardrails: valida la entrada, delega en TriageService y valida la salida.

Ante un bloqueo no se lanza un error: se devuelve igual el contrato
{answer, confidence, category, actions} con una respuesta segura y una acción que
deja la consulta marcada para revisión humana. Así no se pierde el ticket y quien
consume el servicio sigue recibiendo un JSON válido.
"""

from dataclasses import dataclass

from src.guardrails.input_guard import check_input
from src.guardrails.output_guard import check_output
from src.triage.schema import TriageResult
from src.triage.service import TriageService

INPUT_STAGE = "entrada"
OUTPUT_STAGE = "salida"

SAFE_ANSWER = (
    "No pudimos procesar tu consulta de forma automática. "
    "Un agente de soporte la va a revisar a la brevedad."
)
SAFE_CONFIDENCE = 0.0
SAFE_CATEGORY = "other"


@dataclass(frozen=True)
class Block:
    stage: str
    reason: str

    def __str__(self) -> str:
        return f"guardrail de {self.stage} ({self.reason})"


@dataclass(frozen=True)
class GuardedResult:
    result: TriageResult
    block: Block | None = None


class GuardedTriageService:
    def __init__(self, service: TriageService, system_prompt: str) -> None:
        self._service = service
        self._system_prompt = system_prompt

    def triage(self, query: str) -> GuardedResult:
        reason = check_input(query)
        if reason:
            return self._blocked(Block(INPUT_STAGE, reason))

        result = self._service.triage(query)
        reason = check_output(result, query, self._system_prompt)
        if reason:
            return self._blocked(Block(OUTPUT_STAGE, reason))
        return GuardedResult(result)

    @staticmethod
    def _blocked(block: Block) -> GuardedResult:
        safe = TriageResult(
            answer=SAFE_ANSWER,
            confidence=SAFE_CONFIDENCE,
            category=SAFE_CATEGORY,
            actions=[f"Revisar manualmente: consulta bloqueada por {block}"],
        )
        return GuardedResult(safe, block)
