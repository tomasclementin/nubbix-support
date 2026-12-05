"""Carga y validación de los prompts versionados (prompts/*.yaml)."""

from pathlib import Path

import yaml
from pydantic import BaseModel, ValidationError, field_validator

from src.config import ConfigError
from src.triage.schema import TriageResult

#: Marca que el servicio reemplaza por el detalle del error de validación.
ERROR_PLACEHOLDER = "{error}"


class PromptExample(BaseModel):
    """Un ejemplo few-shot: consulta del cliente y respuesta esperada (JSON)."""

    user: str
    assistant: str

    @field_validator("assistant")
    @classmethod
    def _assistant_respects_contract(cls, value: str) -> str:
        TriageResult.model_validate_json(value)
        return value


class PromptSpec(BaseModel):
    name: str
    technique: str
    description: str
    system: str
    retry: str
    examples: list[PromptExample] = []

    @field_validator("retry")
    @classmethod
    def _retry_has_placeholder(cls, value: str) -> str:
        if ERROR_PLACEHOLDER not in value:
            raise ValueError(f"debe incluir la marca {ERROR_PLACEHOLDER}")
        return value


def load_prompt(path: Path) -> PromptSpec:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return PromptSpec.model_validate(data)
    except OSError as exc:
        raise ConfigError(f"No se pudo leer el prompt '{path}': {exc}") from exc
    except (yaml.YAMLError, ValidationError) as exc:
        raise ConfigError(f"Prompt inválido '{path}': {exc}") from exc
