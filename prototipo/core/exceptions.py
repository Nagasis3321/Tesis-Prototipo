"""Errores de puerto: fallos de contrato, no de una técnica concreta."""


class PrototipoError(Exception):
    """Base del núcleo experimental."""


class GateDeniedError(PrototipoError):
    def __init__(self, code: str, reason: str):
        self.code = code
        self.reason = reason
        super().__init__(f"{reason} [{code}]")


class RequiresQueryError(PrototipoError):
    """El Strategy declara requires_query=True pero no recibió Query."""


class UnsupportedRepresentationError(PrototipoError):
    """S6 no puede empaquetar/enviar EMBEDDINGS (p. ej. Groq/OpenAI)."""

    def __init__(self, kind: str, client: str):
        self.kind = kind
        self.client = client
        super().__init__(
            f"Representación {kind} no soportada por el cliente LLM '{client}'. "
            "Descarte de C3 por incompatibilidad de puerto, no por un if en process_chain."
        )


class UnknownComponentError(PrototipoError):
    def __init__(self, kind: str, name: str):
        self.kind = kind
        self.name = name
        super().__init__(f"No hay '{name}' registrado como '{kind}'.")


class UnknownMethodError(PrototipoError):
    def __init__(self, method_id: str):
        self.method_id = method_id
        super().__init__(
            f"El método de compresión '{method_id}' no está en el catálogo externo."
        )


class UnknownSequenceError(PrototipoError):
    def __init__(self, name: str):
        self.name = name
        super().__init__(
            f"No hay una secuencia de compresión llamada '{name}' "
            "(archivo externo en compression/sequences/)."
        )


class SequenceNameMismatchError(PrototipoError):
    """El `name` del YAML debe coincidir con el nombre del archivo (sin extensión)."""

    def __init__(self, filename_stem: str, declared_name: str):
        self.filename_stem = filename_stem
        self.declared_name = declared_name
        super().__init__(
            f"La secuencia en '{filename_stem}' declara name='{declared_name}'. "
            "El nombre del archivo y el campo name deben coincidir."
        )


class TooManyTechniquesError(PrototipoError):
    """El generador de contextos acepta como máximo 3 técnicas en paralelo."""

    def __init__(self, count: int, max_n: int = 3):
        self.count = count
        self.max_n = max_n
        super().__init__(
            f"Se pidieron {count} técnicas; el máximo es {max_n} "
            "(evaluación comparativa ciega del prototipo)."
        )


class EmptyTechniquesError(PrototipoError):
    def __init__(self):
        super().__init__("Hace falta al menos una técnica de compresión.")


class KnowledgeBaseMissingError(PrototipoError):
    """La KB de ElMisio no está en disco: no hay contrato S4 que verificar."""

    def __init__(self, path):
        self.path = path
        super().__init__(
            f"No hay base de conocimiento en '{path}'. "
            "Sin esa carpeta la suite S1–S4 no puede asegurar el retrieval de ElMisio. "
            "Copiá `backend/base_conocimiento_resumido/` (PDFs por categoría) y volvé a correr."
        )
