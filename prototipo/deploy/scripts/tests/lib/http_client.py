"""Cliente HTTP compartido para el kit pre-público VPS.

Carga `prototipo/.env`, login admin y requests JSON sin filtrar secretos.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

def _repo_root() -> Path:
    here = Path(__file__).resolve()
    for cand in [here, *here.parents]:
        if (cand / "prototipo").is_dir() and (cand / "prototipo" / "lab").is_dir():
            return cand
        if cand.name == "prototipo" and (cand / "lab").is_dir():
            return cand.parent
    for cand in (Path("/app"), Path.cwd()):
        if (cand / "prototipo").is_dir():
            return cand
    return here.parents[5] if len(here.parents) > 5 else here.parent


ROOT = _repo_root()
ENV_FILE = ROOT / "prototipo" / ".env"

DEFAULT_BASE = os.environ.get(
    "TESIS_API_BASE",
    "https://tesis.ibstudio.tech/api",
)
DEFAULT_WEB = os.environ.get(
    "TESIS_WEB_BASE",
    "https://tesis.ibstudio.tech",
)
DEFAULT_TIMEOUT = 300.0


def web_origin_from_api_base(api_base: str, override: str | None = None) -> str:
    """Deriva el origen del front (nginx/Angular) a partir del base del API."""
    if override and override.strip():
        return override.rstrip("/")
    env_web = (os.environ.get("TESIS_WEB_BASE") or "").strip()
    if env_web:
        return env_web.rstrip("/")
    base = api_base.rstrip("/")
    if base.endswith("/api"):
        return base[: -len("/api")] or DEFAULT_WEB
    # API directo (localhost:8000): front típico en :4200 o compose web :80
    if base.endswith(":8000"):
        return base[: -len(":8000")] + ":4200"
    return DEFAULT_WEB


def load_dotenv(path: Path | None = None, *, override: bool = False) -> None:
    env_path = path or ENV_FILE
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if not key:
            continue
        if override or key not in os.environ:
            os.environ[key] = val


def load_admin_env_files() -> list[str]:
    """Carga credenciales admin.

    1) `prototipo/.env` (no pisa process env)
    2) `vps_admin.env` (gitignored) **pisa** claves admin: el .env local suele
       diferir del VPS y era la causa del HTTP 401.
    """
    loaded: list[str] = []
    if ENV_FILE.is_file():
        load_dotenv(ENV_FILE, override=False)
        loaded.append(str(ENV_FILE))
    vps_env = Path(__file__).resolve().parent / "vps_admin.env"
    if vps_env.is_file():
        raw_map: dict[str, str] = {}
        for raw in vps_env.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            raw_map[key.strip()] = val.strip().strip('"').strip("'")
        for key in (
            "TESIS_ADMIN_USER",
            "TESIS_ADMIN_PASSWORD",
            "TESIS_ADMIN_USERS",
            "TESIS_ADMIN_PASSWORD_HASH",
            "TESIS_API_BASE",
            "TESIS_WEB_BASE",
        ):
            if key in raw_map and raw_map[key]:
                os.environ[key] = raw_map[key]
        loaded.append(str(vps_env))
    return loaded


def admin_credentials() -> tuple[str, str]:
    user = (os.environ.get("TESIS_ADMIN_USER") or "admin").strip()
    password = (os.environ.get("TESIS_ADMIN_PASSWORD") or "").strip()
    # Si hay multi-admins y el user legacy falla, el caller puede probar Isaac.
    return user, password


def admin_login_candidates() -> list[tuple[str, str]]:
    """Lista (user, password) a probar: legacy + TESIS_ADMIN_USERS."""
    load_admin_env_files()
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    user, password = admin_credentials()
    if password:
        out.append((user, password))
        seen.add(user.lower())
    multi = (os.environ.get("TESIS_ADMIN_USERS") or "").strip()
    for chunk in multi.replace("\n", ",").split(","):
        piece = chunk.strip()
        if not piece or ":" not in piece:
            continue
        u, p = piece.split(":", 1)
        u, p = u.strip(), p.strip()
        if u and p and u.lower() not in seen:
            out.append((u, p))
            seen.add(u.lower())
    return out


def http_json(
    method: str,
    url: str,
    body: dict[str, Any] | None = None,
    token: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> tuple[int, Any, int]:
    """Devuelve (status, body_parseado, wall_ms). No imprime secretos."""
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            code = int(resp.status)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        code = int(exc.code)
    except Exception as exc:
        wall = int((time.perf_counter() - t0) * 1000)
        return 0, {"error": type(exc).__name__, "detail": str(exc)[:300]}, wall
    wall = int((time.perf_counter() - t0) * 1000)
    try:
        parsed: Any = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        parsed = raw
    return code, parsed, wall


def http_compare_stream(
    url: str,
    body: dict[str, Any],
    *,
    token: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> tuple[int, dict[str, Any], int]:
    """POST SSE a /v1/compare/stream. Devuelve (status, payload_compatible, wall_ms).

    payload_compatible imita lo mínimo del compare sync: mode, conversation_id, answers.
    """
    data = json.dumps(body).encode("utf-8")
    headers = {
        "Accept": "text/event-stream",
        "Content-Type": "application/json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    t0 = time.perf_counter()
    answers: list[dict[str, Any]] = []
    meta: dict[str, Any] = {}
    done_ok: bool | None = None
    error_msg: str | None = None
    code = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            code = int(resp.status)
            event_name = "message"
            data_lines: list[str] = []
            while True:
                raw_line = resp.readline()
                if not raw_line:
                    break
                line = raw_line.decode("utf-8", errors="replace")
                if line.startswith("event:"):
                    event_name = line[6:].strip() or "message"
                    continue
                if line.startswith("data:"):
                    data_lines.append(line[5:].lstrip())
                    continue
                if line.strip() == "":
                    if not data_lines:
                        event_name = "message"
                        continue
                    payload_raw = "".join(data_lines).strip()
                    data_lines = []
                    try:
                        payload = json.loads(payload_raw) if payload_raw else {}
                    except json.JSONDecodeError:
                        payload = {"raw": payload_raw[:300]}
                    if event_name == "meta" and isinstance(payload, dict):
                        meta = payload
                    elif event_name == "answer_done" and isinstance(payload, dict):
                        answers.append(
                            {
                                "label": payload.get("label"),
                                "answer": payload.get("answer") or "",
                            }
                        )
                    elif event_name == "error" and isinstance(payload, dict):
                        error_msg = str(payload.get("message") or payload)[:300]
                    elif event_name == "done" and isinstance(payload, dict):
                        done_ok = bool(payload.get("ok"))
                        break
                    event_name = "message"
    except urllib.error.HTTPError as exc:
        code = int(exc.code)
        raw = exc.read().decode("utf-8", errors="replace")[:400]
        wall = int((time.perf_counter() - t0) * 1000)
        return code, {"error": "HTTPError", "detail": raw, "mode": None}, wall
    except Exception as exc:
        wall = int((time.perf_counter() - t0) * 1000)
        return (
            0,
            {"error": type(exc).__name__, "detail": str(exc)[:300], "mode": None},
            wall,
        )
    wall = int((time.perf_counter() - t0) * 1000)
    mode = meta.get("mode")
    if done_ok is False and not mode:
        mode = None
    elif mode is None and answers:
        mode = "context"
    out: dict[str, Any] = {
        "mode": mode,
        "conversation_id": meta.get("conversation_id"),
        "answers": answers,
        "stream_done_ok": done_ok,
    }
    if error_msg:
        out["error"] = error_msg
    return code, out, wall


def http_text(
    method: str,
    url: str,
    token: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> tuple[int, str, int]:
    headers = {"Accept": "*/*"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=None, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            code = int(resp.status)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        code = int(exc.code)
    except Exception as exc:
        wall = int((time.perf_counter() - t0) * 1000)
        return 0, f"{type(exc).__name__}: {exc}"[:400], wall
    wall = int((time.perf_counter() - t0) * 1000)
    return code, raw, wall


def http_bytes(
    method: str,
    url: str,
    *,
    accept: str = "*/*",
    timeout: float = 60.0,
    user_agent: str = "tesis-prepublic-front/1.0",
) -> tuple[int, bytes, int, str]:
    """GET/HEAD de assets HTML/JS/CSS. Devuelve (status, body, wall_ms, content_type)."""
    headers = {
        "Accept": accept,
        "User-Agent": user_agent,
    }
    req = urllib.request.Request(url, data=None, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            code = int(resp.status)
            ctype = str(resp.headers.get("Content-Type") or "")
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        code = int(exc.code)
        ctype = str(exc.headers.get("Content-Type") or "") if exc.headers else ""
    except Exception as exc:
        wall = int((time.perf_counter() - t0) * 1000)
        return 0, str(exc).encode("utf-8", errors="replace")[:400], wall, ""
    wall = int((time.perf_counter() - t0) * 1000)
    return code, raw, wall, ctype


def wait_health(base: str, tries: int = 40, sleep_s: float = 3.0) -> dict[str, Any]:
    base = base.rstrip("/")
    last: dict[str, Any] = {}
    for _ in range(tries):
        code, body, _wall = http_json("GET", f"{base}/v1/health", timeout=30.0)
        if code == 200 and isinstance(body, dict) and body.get("ok"):
            return body
        last = body if isinstance(body, dict) else {"raw": body, "status": code}
        time.sleep(sleep_s)
    raise RuntimeError(f"API health no respondió a tiempo: {last!r}"[:400])


def login_admin(base: str, timeout: float = 60.0) -> str:
    load_admin_env_files()
    candidates = admin_login_candidates()
    if not candidates:
        raise RuntimeError(
            "Falta TESIS_ADMIN_PASSWORD (env, prototipo/.env o vps_admin.env). "
            "Corré: py -3 prototipo/deploy/scripts/vps_prepublic/sync_admin_from_vps.py"
        )
    tried: list[str] = []
    last_detail = ""
    for user, password in candidates:
        code, body, _wall = http_json(
            "POST",
            f"{base.rstrip('/')}/v1/auth/login",
            {"username": user, "password": password},
            timeout=timeout,
        )
        if code == 200 and isinstance(body, dict) and body.get("access_token"):
            return str(body["access_token"])
        tried.append(f"{user!r}:{code}")
        if isinstance(body, dict):
            d = body.get("detail")
            if isinstance(d, dict):
                last_detail = str(d.get("code") or d.get("message") or "")
            elif d:
                last_detail = str(d)[:120]
    raise RuntimeError(
        f"login admin falló tried={tried}"
        + (f" ({last_detail})" if last_detail else "")
        + " — el .env local suele diferir del VPS. "
        "Sync: py -3 prototipo/deploy/scripts/vps_prepublic/sync_admin_from_vps.py"
    )


def extract_participant_id(
    invited: dict[str, Any],
    *,
    email: str | None = None,
    dni: str | None = None,
) -> str | None:
    """Resuelve participant_id sin confiar solo en current_id (carrera concurrente)."""
    if not isinstance(invited, dict):
        return None
    direct = invited.get("participant_id")
    if direct:
        return str(direct)
    if isinstance(invited.get("participant"), dict) and invited["participant"].get("id"):
        return str(invited["participant"]["id"])

    state = invited.get("state") or {}
    people = list(state.get("participants") or [])
    # Preferir match por email/dni (respuesta scoped suele traer 1 persona).
    email_n = (email or "").strip().lower()
    dni_n = "".join(c for c in (dni or "") if c.isdigit())
    for person in people:
        if not isinstance(person, dict):
            continue
        p_email = str(person.get("email") or "").strip().lower()
        p_dni = "".join(c for c in str(person.get("dni") or "") if c.isdigit())
        if email_n and p_email == email_n:
            return str(person.get("id") or "") or None
        if dni_n and p_dni == dni_n:
            return str(person.get("id") or "") or None
    if len(people) == 1 and isinstance(people[0], dict) and people[0].get("id"):
        return str(people[0]["id"])
    pid = state.get("current_id")
    return str(pid) if pid else None


def percentile(sorted_vals: list[float], pct: float) -> float | None:
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    if f == c:
        return float(sorted_vals[f])
    return float(sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f))
