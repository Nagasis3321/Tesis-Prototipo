"""Corre toda la suite acumulada de prototipo/tests (fases viejas y nuevas)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in [here, *here.parents]:
        if (parent / "prototipo" / "tests").is_dir():
            return parent
    raise SystemExit("No se encontró prototipo/tests (¿cwd fuera del repo Tesis?)")


def main() -> int:
    root = repo_root()
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        [str(root), env.get("PYTHONPATH", "")]
    ).rstrip(os.pathsep)
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        str(root / "prototipo" / "tests"),
        "-q",
        "--tb=short",
    ]
    print("cwd:", root)
    print(" ".join(cmd))
    return subprocess.call(cmd, cwd=str(root), env=env)


if __name__ == "__main__":
    raise SystemExit(main())
