from dataclasses import dataclass


@dataclass(frozen=True)
class Fragmento:
    """Unidad de búsqueda y de cita: un campo, un nodo, una pregunta o un código de error."""

    id: str
    documento: str  # anexo20 | faq | matriz
    seccion: str  # ruta legible para citar
    tipo: str  # campo | nodo | pregunta | error
    texto: str
