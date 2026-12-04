"""Errores del servicio de triage (distintos de los errores de proveedores)."""


class InvalidOutputError(Exception):
    """El modelo no devolvió un JSON que cumpla el contrato tras todos los intentos."""

    def __init__(self, attempts: int, last_error: str) -> None:
        super().__init__(
            f"El modelo no respetó el contrato tras {attempts} intento(s). "
            f"Último error: {last_error}"
        )
        self.attempts = attempts
        self.last_error = last_error
