from dataclasses import dataclass


@dataclass(frozen=True)
class Fragmento:
    """Unidad de búsqueda y de cita: un campo, un nodo, una sección, una pregunta o un código de error."""

    id: str
    documento: str  # anexo20 | faq | matriz | pagos20 | matrizpagos20 | nomina12
    seccion: str  # ruta legible para citar
    tipo: str  # campo | nodo | apéndice | sección | pregunta | error
    texto: str


@dataclass(frozen=True)
class Documento:
    """Fuente del SAT de la que salen fragmentos. Lo que el documento no declara queda en None."""

    id: str  # anexo20 | faq | matriz | pagos20 | matrizpagos20 | nomina12: el prefijo de los ids de sus fragmentos
    titulo: str
    version: str
    actualizacion: str | None  # fecha ISO de la última revisión que declara el documento
    archivo: str  # en docs/fuentes/
