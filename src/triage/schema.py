"""Contrato de salida del servicio de triage: {answer, confidence, category, actions}."""

from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["billing", "technical", "account", "other"]


class TriageResult(BaseModel):
    answer: str = Field(
        min_length=1, description="Respuesta propuesta para el cliente."
    )
    confidence: float = Field(
        ge=0.0, le=1.0, description="Confianza del modelo (0 a 1)."
    )
    category: Category
    actions: list[str] = Field(description="Acciones sugeridas para el agente humano.")
