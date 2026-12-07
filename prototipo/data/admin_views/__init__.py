"""Vistas admin materializadas en disco + índice Redis de punteros."""

from prototipo.data.admin_views.materialize import ADMIN_VIEW_IDS

__all__ = [
    "ADMIN_VIEW_IDS",
    "AdminViewIndex",
    "AdminViewStore",
    "admin_view_index",
    "admin_views_dir",
    "build_view_payload",
]


def __getattr__(name: str):
    if name == "AdminViewStore":
        from prototipo.data.admin_views.store import AdminViewStore

        return AdminViewStore
    if name == "admin_views_dir":
        from prototipo.data.admin_views.store import admin_views_dir

        return admin_views_dir
    if name in {"AdminViewIndex", "admin_view_index"}:
        from prototipo.data.admin_views.index import AdminViewIndex, admin_view_index

        return AdminViewIndex if name == "AdminViewIndex" else admin_view_index
    if name == "build_view_payload":
        from prototipo.data.admin_views.materialize import build_view_payload

        return build_view_payload
    raise AttributeError(name)
