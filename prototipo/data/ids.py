"""Identificadores durables únicos (trazas, compares). Evita colisiones en el mismo ms."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any


def durable_id(prefix: str, *parts: Any, max_len: int = 48) -> str:
    stamp = int(datetime.now(timezone.utc).timestamp() * 1000)
    nonce = secrets.token_hex(3)
    chunks = [prefix]
    for part in parts:
        if part is None or part == "":
            continue
        chunks.append(str(part).replace(" ", ""))
    chunks.append(str(stamp))
    chunks.append(nonce)
    ident = "-".join(chunks)
    return ident[:max_len]
