"""CLI de triage: python -m src.main "consulta del cliente"."""

import argparse
import sys

from dotenv import load_dotenv

from src.bootstrap import build_triage_service
from src.config import ConfigError
from src.providers.errors import ProviderError
from src.triage.errors import InvalidOutputError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m src.main",
        description="Clasifica una consulta de soporte y propone respuesta y acciones.",
    )
    parser.add_argument("query", help="Consulta del cliente en texto libre.")
    args = parser.parse_args(argv)

    load_dotenv()
    try:
        outcome = build_triage_service().triage(args.query)
    except (ConfigError, ProviderError, InvalidOutputError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if outcome.block:
        # Solo el motivo: nunca se repite el texto de la consulta bloqueada.
        print(
            f"Aviso: consulta bloqueada por {outcome.block}; se devolvió una respuesta segura.",
            file=sys.stderr,
        )
    print(outcome.result.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
