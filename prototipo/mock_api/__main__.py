"""Punto de entrada CLI: `py -3 -m prototipo.mock_api`."""

from __future__ import annotations

import os

from .server import MockApiServer


def main() -> None:
    host = os.environ.get("MOCK_HOST", "0.0.0.0")
    port = int(os.environ.get("MOCK_PORT", "8000") or 8000)
    srv = MockApiServer((host, port))
    print(f"[mock-api] Escuchando en http://{host}:{port} (sin modelos ni DB)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n[mock-api] Deteniendo servidor mock...", flush=True)
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
