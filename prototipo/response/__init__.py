"""Módulo de respuesta al usuario (evaluación comparativa ciega)."""

from prototipo.response.user_response import (
    apply_user_rating,
    attach_automated_scores,
    build_user_facing_response,
    build_user_facing_response_from_orchestrator,
    to_display_dict,
)

__all__ = [
    "apply_user_rating",
    "attach_automated_scores",
    "build_user_facing_response",
    "build_user_facing_response_from_orchestrator",
    "to_display_dict",
]
