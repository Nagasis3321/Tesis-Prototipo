"""Laboratorio de campo del TFC: consentimiento, muestra, trazas y export.

El chat (`/v1/chat`) es el instrumento. Este paquete es el log de la tesis.
Sin consentimiento no entra ninguna fila al corte.
"""

from prototipo.lab.service import LabError, LabService, lab_service
from prototipo.lab.store import get_store, reset_store

__all__ = ["LabError", "LabService", "get_store", "lab_service", "reset_store"]
