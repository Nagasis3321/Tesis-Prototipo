"""Estado inicial del laboratorio: protocolo + banco gold. Sin testers ficticios."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from prototipo.data.ledger import empty_ledger


def _protocol_kb_fingerprint() -> str:
    """Huella congelada del corte (= golden S4). Evita el placeholder a3f2."""
    golden = Path(__file__).resolve().parents[1] / "tests" / "goldens" / "kb_fingerprint.txt"
    try:
        text = golden.read_text(encoding="utf-8").strip()
        if text:
            return text
    except OSError:
        pass
    return "kb:elmisio:resumido:a3f2"


DEFAULT_KB_FINGERPRINT = _protocol_kb_fingerprint()
DEFAULT_API_VERSION = "v1"
PROTOCOL_VERSION = "v1.4"
GOLD_PER_SESSION = 10
INCLUSION_TEXT = (
    "Mayor de 18 años, lee español, completa consentimiento "
    "y al menos 10 consultas gold con elección ciega y valoración."
)
EXCLUSION_TEXT = (
    "Sesión incompleta, consentimiento rechazado, "
    "fingerprint de KB distinto al del corte."
)

GOLD: list[dict[str, Any]] = [
    {
        "id": "G01",
        "category": "Identidad",
        "difficulty": "baja",
        "prompt": "¿Cómo tramito el DNI en RENAPER?",
        "expected_hint": "Requisitos, turno y lugares de emisión.",
        "gold_answer": (
            "El DNI se tramita ante el RENAPER. Hay que reunir los requisitos vigentes, "
            "sacar turno y presentarse en un lugar de emisión habilitado. El trámite puede "
            "ser de documento nuevo, renovación o actualización de datos. Conviene confirmar "
            "en el canal oficial el turno, la sede y la documentación antes de acercarse."
        ),
    },
    {
        "id": "G02",
        "category": "Transporte",
        "difficulty": "media",
        "prompt": "¿Qué es el boleto estudiantil provincial?",
        "expected_hint": "Beneficio, requisitos y dónde se gestiona.",
        "gold_answer": (
            "El boleto estudiantil provincial es un beneficio de transporte para estudiantes. "
            "Para acceder hay que cumplir los requisitos del programa y gestionarlo en el "
            "organismo que lo administra. Suele pedirse documentación que acredite la "
            "condición de estudiante. El canal oficial de la provincia indica el alta o la renovación."
        ),
    },
    {
        "id": "G03",
        "category": "Domicilio",
        "difficulty": "baja",
        "prompt": "¿Dónde saco el certificado de domicilio?",
        "expected_hint": "Autoridad emisora y documentación.",
        "gold_answer": (
            "El certificado de domicilio lo emite la autoridad local competente, en general "
            "la policía o el municipio según el lugar. Se presenta la documentación que "
            "acredite identidad y el domicilio. El trámite suele ser presencial. Conviene "
            "confirmar en la dependencia de tu domicilio qué papeles piden y el horario."
        ),
    },
    {
        "id": "G04",
        "category": "Energía",
        "difficulty": "media",
        "prompt": "¿Cómo doy de alta el servicio de luz en EMSA y qué papeles necesito?",
        "expected_hint": "Alta de servicio, DNI y deuda no excluyente.",
        "gold_answer": (
            "El alta de luz en EMSA se inicia como trámite de servicio. Suele pedirse DNI "
            "y datos del inmueble; la deuda no es excluyente para gestionar. Se puede "
            "comenzar por la plataforma digital o en una oficina comercial. Conviene "
            "confirmar requisitos vigentes y el estado de la cuenta antes de presentarse."
        ),
    },
    {
        "id": "G05",
        "category": "Salud",
        "difficulty": "alta",
        "prompt": "¿Cómo saco un turno en un hospital público?",
        "expected_hint": "Vía digital o presencial, documentación.",
        "gold_answer": (
            "Un turno en un hospital público se saca por vía digital o de forma presencial, "
            "según el establecimiento. Suele pedirse documentación de identidad y, si aplica, "
            "cobertura o residencia. Cada hospital informa el canal de turnos y los requisitos. "
            "Conviene consultar el sitio o la mesa de entradas del hospital antes de acercarse."
        ),
    },
    {
        "id": "G06",
        "category": "Tránsito",
        "difficulty": "media",
        "prompt": "¿Qué necesito para renovar la licencia de conducir?",
        "expected_hint": "Exámenes, vencimiento y municipio.",
        "gold_answer": (
            "Para renovar la licencia de conducir hay que cumplir los exámenes que pide el "
            "municipio y hacerlo antes o al vencimiento. La documentación y los controles "
            "médico, teórico o práctico los fija cada municipio. El trámite se gestiona en "
            "la municipalidad o el organismo de tránsito del domicilio. Conviene verificar "
            "el vencimiento y el turno en el canal oficial del municipio."
        ),
    },
    {
        "id": "G07",
        "category": "Energía",
        "difficulty": "baja",
        "prompt": "¿Cuál es el horario de la oficina comercial de EMSA en Posadas?",
        "expected_hint": "Días y horas de atención de la oficina comercial.",
        "gold_answer": (
            "EMSA informa el horario de su oficina comercial de Posadas en el canal oficial "
            "y en las oficinas de atención. El horario puede variar por feriados o guardias. "
            "Conviene confirmar el día, la hora de cierre y si el trámite que necesitás "
            "se hace en esa sede o por la plataforma digital."
        ),
    },
    {
        "id": "G08",
        "category": "Municipio",
        "difficulty": "baja",
        "prompt": "¿Cómo puedo contactar a la Municipalidad de Posadas?",
        "expected_hint": "Sitio web, redes y 0800-888-2483.",
        "gold_answer": (
            "La Municipalidad de Posadas se contacta por su sitio web oficial, redes sociales "
            "o por teléfono al 0800-888-2483. Ese canal sirve para orientarse sobre trámites, "
            "turnos y oficinas. Conviene tener a mano DNI y el dato del trámite antes de llamar."
        ),
    },
    {
        "id": "G09",
        "category": "Identidad",
        "difficulty": "media",
        "prompt": "¿Qué trámites relacionados con el DNI se pueden realizar?",
        "expected_hint": "DNI en el celular, primer DNI, actualización, 24 horas y exprés.",
        "gold_answer": (
            "Los trámites de DNI incluyen documento en el celular, primer DNI, actualización "
            "de datos, nuevo ejemplar, DNI 24 horas y DNI exprés. Cada modalidad tiene "
            "requisitos y plazos propios. El canal oficial de RENAPER indica cuál corresponde "
            "y qué documentación llevar."
        ),
    },
    {
        "id": "G10",
        "category": "Tributos",
        "difficulty": "alta",
        "prompt": "¿Cómo consulto la situación fiscal en ATM con clave fiscal?",
        "expected_hint": "ATM, clave fiscal e ingresos brutos.",
        "gold_answer": (
            "La situación fiscal se consulta en la Agencia Tributaria de Misiones (ATM) "
            "con clave fiscal. Desde ese acceso se ven obligaciones como ingresos brutos "
            "y el estado de la cuenta. Si no tenés clave, el organismo indica cómo obtenerla. "
            "Conviene usar el canal oficial de ATM y no compartir la clave."
        ),
    },
    {
        "id": "G11",
        "category": "Identidad",
        "difficulty": "media",
        "prompt": "¿Qué necesito para sacar el pasaporte en RENAPER?",
        "expected_hint": "DNI vigente, turno y requisitos de pasaporte.",
        "gold_answer": (
            "El pasaporte se tramita ante el RENAPER con DNI vigente, turno y la "
            "documentación que pida el organismo. El arancel y si hace falta partida o "
            "fotos los informa el canal oficial. Conviene confirmar sede y requisitos "
            "antes de acercarse."
        ),
    },
    {
        "id": "G12",
        "category": "Salud",
        "difficulty": "media",
        "prompt": "¿Cuáles son las vacunas del calendario de vacunación en Misiones?",
        "expected_hint": "Calendario, grupos y vacunatorios.",
        "gold_answer": (
            "El calendario de vacunación de Misiones cubre las vacunas del programa "
            "nacional y refuerzos según la edad o el grupo de riesgo. Se aplican en "
            "vacunatorios y centros de salud. El listado vigente y si hace falta turno "
            "lo informa Salud Pública."
        ),
    },
    {
        "id": "G13",
        "category": "Energía",
        "difficulty": "media",
        "prompt": "¿Cómo me doy de baja del servicio de luz en EMSA?",
        "expected_hint": "Baja de servicio y deuda pendiente.",
        "gold_answer": (
            "La baja de luz en EMSA es el trámite de Baja de Servicio. Suele pedirse DNI "
            "y datos de la cuenta; la deuda no es excluyente para iniciar. Se gestiona "
            "en oficina comercial o por el canal digital oficial. Conviene confirmar "
            "el estado de la cuenta antes de presentarse."
        ),
    },
    {
        "id": "G14",
        "category": "Municipio",
        "difficulty": "baja",
        "prompt": "¿Qué servicios y trámites ofrece la Municipalidad de Posadas?",
        "expected_hint": "Barrios, transporte, denuncias, IMUSA, licencia, cultura y pagos.",
        "gold_answer": (
            "La Municipalidad de Posadas cubre trámites de barrios y ciudad, transporte "
            "público, denuncias, IMUSA, licencia de conducir, cultura y turismo, y pagos "
            "municipales. Cada área tiene requisitos propios. El sitio oficial o el "
            "0800-888-2483 orientan el canal correcto."
        ),
    },
    {
        "id": "G15",
        "category": "Municipio",
        "difficulty": "baja",
        "prompt": "¿Qué es el IMUSA?",
        "expected_hint": "Instituto Municipal de Sanidad Animal.",
        "gold_answer": (
            "El IMUSA es el Instituto Municipal de Sanidad Animal de Posadas. Atiende "
            "servicios vinculados a mascotas y sanidad animal en el municipio. El canal "
            "oficial de la Municipalidad indica horarios, requisitos y cómo iniciar un "
            "trámite."
        ),
    },
]

# Las 15 gold rotan en el bloque obligatorio de 10 (priorizando las menos usadas).
# Las que no salieron en el bloque de un tester quedan como sugerencias post-cupo.
SUGGESTED_EXTRA: list[dict[str, Any]] = [dict(item) for item in GOLD[10:]]

METHODS = [
    "identity",
    "truncate_chars",
    "pruning",
    "llmlingua2",
    "rerank_then_truncate",
    "compact",
]

# Campaña humana del TFC = freeze_six (evaluation/campaign_s5/freeze_six.yaml).
# El compare HTTP admite ≤3 a la vez: se asignan las 6 y se rota una terna por turno.
CANONICAL_COMPARE = (
    "identity",
    "truncate_chars",
    "llmlingua2",
    "pruning",
    "rerank_then_llmlingua2",
    "rerank_then_summarization",
)

COMPARE_PARALLEL = 3
CANONICAL_GOLD_IDS = tuple(item["id"] for item in GOLD)
# Asignaciones previas a freeze_six (solo 3 políticas fijas).
_LEGACY_COMPARE_TRIPLES = (
    frozenset({"identity", "truncate_chars", "rerank_then_truncate"}),
    frozenset({"identity", "truncate_chars", "pruning"}),
    frozenset({"identity", "pruning", "llmlingua2"}),
    frozenset({"identity", "llmlingua2", "compact"}),
)


def _hash_seed(seed: str) -> int:
    h = 2166136261
    for ch in seed or "":
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def shuffle_methods(items: list[str] | tuple[str, ...], seed: str) -> list[str]:
    """Baraja estable uint32 (misma fórmula que el front `shuffleMethods`).

    El LCG queda en 0..2**32-1; el módulo es sin signo. En JS hay que usar
    `>>> 0` y `h % (i + 1)`, nunca `Math.abs(h)`.
    """
    copy = [str(item) for item in items]
    h = _hash_seed(seed)
    for i in range(len(copy) - 1, 0, -1):
        h = (h * 1664525 + 1013904223) & 0xFFFFFFFF
        j = h % (i + 1)
        copy[i], copy[j] = copy[j], copy[i]
    return copy


def freeze_six_methods(seed: str) -> list[str]:
    """Pool freeze_six barajado por seed de participante."""
    return shuffle_methods(CANONICAL_COMPARE, seed)


def covers_freeze_six(method_ids: list[str] | tuple[str, ...] | None) -> bool:
    got = {str(item).strip() for item in (method_ids or []) if item and str(item).strip()}
    return set(CANONICAL_COMPARE) <= got


def next_gold_id(gold: list[dict[str, Any]]) -> str:
    nums: list[int] = []
    for item in gold:
        gid = str(item.get("id") or "")
        if gid[:1] == "G" and gid[1:].isdigit():
            nums.append(int(gid[1:]))
    return f"G{(max(nums) + 1) if nums else 1:02d}"


def _upgrade_stale_compare_assignments(state: dict[str, Any]) -> bool:
    """Reescribe bloques compare viejos (3 políticas) al pool freeze_six."""
    changed = False
    for person in state.get("participants") or []:
        assigned = person.get("assigned")
        if not isinstance(assigned, dict):
            continue
        methods = [str(m).strip() for m in (assigned.get("method_ids") or []) if m]
        protocol = str(assigned.get("protocol") or "")
        legacy = frozenset(methods) in _LEGACY_COMPARE_TRIPLES
        compare_stale = protocol == "compare" and not covers_freeze_six(methods)
        if not (legacy or compare_stale):
            continue
        seed = str(assigned.get("seed") or person.get("id") or "elm")
        assigned["protocol"] = "compare"
        assigned["method_ids"] = freeze_six_methods(seed)
        changed = True
    return changed


def apply_canonical_campaign(state: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Upsert G01–G15, gold_per_session=10 y pool freeze_six en compare."""
    changed = False
    canonical = {item["id"]: dict(item) for item in GOLD}
    existing = list(state.get("gold") or [])
    extras = [dict(item) for item in existing if str(item.get("id") or "") not in canonical]
    merged = [dict(item) for item in GOLD]
    merged.extend(extras)

    def _sig(rows: list[dict[str, Any]]) -> list[tuple[str, str, str, str]]:
        out: list[tuple[str, str, str, str]] = []
        for row in rows:
            out.append(
                (
                    str(row.get("id") or ""),
                    str(row.get("prompt") or ""),
                    str(row.get("category") or ""),
                    str(row.get("gold_answer") or ""),
                )
            )
        return out

    if _sig(existing) != _sig(merged):
        state["gold"] = merged
        changed = True

    proto = state.setdefault("protocol", {})
    if str(proto.get("version") or "") != PROTOCOL_VERSION:
        proto["version"] = PROTOCOL_VERSION
        changed = True
    if int(proto.get("gold_per_session") or 0) != GOLD_PER_SESSION:
        proto["gold_per_session"] = GOLD_PER_SESSION
        changed = True
    if proto.get("inclusion") != INCLUSION_TEXT:
        proto["inclusion"] = INCLUSION_TEXT
        changed = True
    if proto.get("exclusion") != EXCLUSION_TEXT:
        proto["exclusion"] = EXCLUSION_TEXT
        changed = True
    if str(proto.get("kb_fingerprint") or "") != DEFAULT_KB_FINGERPRINT:
        proto["kb_fingerprint"] = DEFAULT_KB_FINGERPRINT
        changed = True
    if _upgrade_stale_compare_assignments(state):
        changed = True
    return state, changed


# Tope de desbalance de exposición (muestras compare por method_id).
USER_EXPOSURE_MAX_SPREAD = 7
GLOBAL_EXPOSURE_MAX_SPREAD = 20

# BIBD(6,3,2): 10 bloques. Cada punto en r=5; cada par con λ=2.
# Garantiza "comparación total": nadie pelea siempre contra el mismo dúo.
_BIBD_6_3_2_BLOCKS: tuple[tuple[int, int, int], ...] = (
    (0, 1, 2),
    (0, 1, 3),
    (0, 2, 4),
    (0, 3, 5),
    (0, 4, 5),
    (1, 2, 5),
    (1, 3, 4),
    (1, 4, 5),
    (2, 3, 4),
    (2, 3, 5),
)


def method_exposure_counts(
    traces: list[dict[str, Any]] | None,
    *,
    pool: list[str] | tuple[str, ...] | None = None,
    participant_id: str | None = None,
) -> dict[str, int]:
    """Cuenta cuántas veces se mostró cada técnica (trazas compare/chat)."""
    methods = [str(m).strip() for m in (pool or CANONICAL_COMPARE) if m and str(m).strip()]
    counts = {m: 0 for m in methods}
    pid = (participant_id or "").strip() or None
    for row in traces or []:
        if pid and str(row.get("participant_id") or "") != pid:
            continue
        mid = str(row.get("method_id") or "").strip()
        if mid in counts:
            counts[mid] += 1
    return counts


def compare_triples_from_traces(
    traces: list[dict[str, Any]] | None,
    *,
    participant_id: str | None = None,
) -> list[frozenset[str]]:
    """Ternas ya jugadas: agrupa method_id por (query_id|conversation_id)."""
    pid = (participant_id or "").strip() or None
    buckets: dict[str, set[str]] = {}
    for row in traces or []:
        if pid and str(row.get("participant_id") or "") != pid:
            continue
        mid = str(row.get("method_id") or "").strip()
        if not mid:
            continue
        qid = str(row.get("query_id") or "").strip()
        cid = str(row.get("conversation_id") or row.get("session_id") or "").strip()
        key = qid or cid or f"row:{id(row)}"
        buckets.setdefault(key, set()).add(mid)
    out: list[frozenset[str]] = []
    for methods in buckets.values():
        if len(methods) >= COMPARE_PARALLEL:
            # Si hubo >3 (reintentos), nos quedamos con las 3 primeras ordenadas
            # solo como firma de terna; el caller usa frozenset de tamaño 3 si aplica.
            frozen = frozenset(methods)
            if len(frozen) == COMPARE_PARALLEL:
                out.append(frozen)
            elif len(frozen) > COMPARE_PARALLEL:
                # firma estable de las 3 lexicográficamente menores (fallback).
                out.append(frozenset(sorted(frozen)[:COMPARE_PARALLEL]))
    return out


def _spread(counts: dict[str, int], keys: list[str]) -> int:
    if not keys:
        return 0
    vals = [int(counts.get(k) or 0) for k in keys]
    return max(vals) - min(vals)


def _pair_key(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a <= b else (b, a)


def pair_exposure_counts(
    triples: list[frozenset[str]] | None,
) -> dict[tuple[str, str], int]:
    """Cuántas veces ya co-apareció cada par de técnicas."""
    from itertools import combinations

    counts: dict[tuple[str, str], int] = {}
    for triple in triples or []:
        for a, b in combinations(sorted(triple), 2):
            key = _pair_key(a, b)
            counts[key] = counts.get(key, 0) + 1
    return counts


def freeze_six_compare_plan(seed: str) -> list[list[str]]:
    """Plan de 10 ternas BIBD(6,3,2) permutado por seed.

    - Cada técnica aparece exactamente 5 veces.
    - Cada par de técnicas co-aparece exactamente 2 veces.
    - El orden de bloques y el etiquetado de puntos dependen del seed
      (cada tester ve un orden distinto, misma estructura).
    """
    labels = shuffle_methods(list(CANONICAL_COMPARE), f"{seed}|labels")
    block_ids = shuffle_methods(
        [str(i) for i in range(len(_BIBD_6_3_2_BLOCKS))],
        f"{seed}|blocks",
    )
    plan: list[list[str]] = []
    for block_id in block_ids:
        idxs = _BIBD_6_3_2_BLOCKS[int(block_id)]
        plan.append([labels[i] for i in idxs])
    return plan


def compare_triple(pool: list[str] | tuple[str, ...], turn: int, seed: str = "") -> list[str]:
    """Elige hasta 3 técnicas del pool (rotación modular sobre C(n,3)).

    En campaña freeze_six preferí el plan BIBD (`freeze_six_compare_plan`).
    """
    from itertools import combinations

    methods = [str(item).strip() for item in pool if item and str(item).strip()]
    unique: list[str] = []
    for method_id in methods:
        if method_id not in unique:
            unique.append(method_id)
    if len(unique) <= COMPARE_PARALLEL:
        return unique
    combos = list(combinations(unique, COMPARE_PARALLEL))
    idx = (_hash_seed(seed) + max(0, int(turn))) % len(combos)
    return list(combos[idx])


def compare_triple_balanced(
    pool: list[str] | tuple[str, ...],
    turn: int,
    seed: str = "",
    *,
    user_counts: dict[str, int] | None = None,
    global_counts: dict[str, int] | None = None,
    used_triples: list[frozenset[str]] | None = None,
    user_max_spread: int = USER_EXPOSURE_MAX_SPREAD,
    global_max_spread: int = GLOBAL_EXPOSURE_MAX_SPREAD,
) -> list[str]:
    """Elige terna con comparación cruzada + balance de exposición.

    Fase 1 (primeras 10 compares freeze_six): plan BIBD(6,3,2).
    Fase 2 (después, indefinida): greedy continuo que:
      - cubre ternas/pares poco vistos (comparativa general),
      - mantiene spread de cantidades usuario/global.

    El índice BIBD usa ``len(used_triples)`` si viene historial; si no, ``turn``.
    """
    from collections import Counter
    from itertools import combinations

    methods = [str(item).strip() for item in pool if item and str(item).strip()]
    unique: list[str] = []
    for method_id in methods:
        if method_id not in unique:
            unique.append(method_id)
    if len(unique) <= COMPARE_PARALLEL:
        return unique

    is_freeze = (
        len(unique) == len(CANONICAL_COMPARE) and set(unique) == set(CANONICAL_COMPARE)
    )
    prior_triples = list(used_triples) if used_triples is not None else None
    if is_freeze:
        # Progreso = max(trazas ya jugadas, índice gold). Si aún no hay trazas
        # pero el índice gold avanzó, igual hay que pasar al siguiente bloque.
        hist_n = len(prior_triples) if prior_triples is not None else 0
        bibd_idx = max(hist_n, max(0, int(turn)))
        if bibd_idx < len(_BIBD_6_3_2_BLOCKS):
            plan = freeze_six_compare_plan(seed or "elm")
            return list(plan[bibd_idx])

    # Fase continua: historial de ternas (si no hay, sintetizar desde BIBD+vacío).
    if prior_triples is None:
        prior_triples = []
        if is_freeze:
            prior_triples = [frozenset(t) for t in freeze_six_compare_plan(seed or "elm")]

    base_user = {m: int((user_counts or {}).get(m) or 0) for m in unique}
    if user_counts is None and prior_triples:
        # Exposición implícita desde ternas previas.
        for triple in prior_triples:
            for mid in triple:
                if mid in base_user:
                    base_user[mid] += 1
    base_global = {m: int((global_counts or {}).get(m) or 0) for m in unique}
    pair_counts = pair_exposure_counts(prior_triples)
    triple_counts = Counter(frozenset(t) for t in prior_triples)
    all_pairs = [_pair_key(a, b) for a, b in combinations(unique, 2)]
    combos = list(combinations(unique, COMPARE_PARALLEL))
    ranked: list[tuple[tuple[int, ...], tuple[str, ...]]] = []
    for combo in combos:
        frozen = frozenset(combo)
        u = dict(base_user)
        g = dict(base_global)
        for mid in combo:
            u[mid] = u.get(mid, 0) + 1
            g[mid] = g.get(mid, 0) + 1
        user_spread = _spread(u, unique)
        global_spread = _spread(g, unique)
        user_sum = sum(base_user[m] for m in combo)
        global_sum = sum(base_global[m] for m in combo)
        user_penalty = 0 if user_spread <= max(0, int(user_max_spread)) else user_spread
        global_penalty = (
            0 if global_spread <= max(0, int(global_max_spread)) else global_spread
        )
        triple_reuse = int(triple_counts.get(frozen, 0))
        pair_after: list[int] = []
        for a, b in combinations(sorted(combo), 2):
            key = _pair_key(a, b)
            pair_after.append(int(pair_counts.get(key, 0)) + 1)
        pair_max = max(pair_after) if pair_after else 0
        pair_sum = sum(pair_after)
        # Spread de TODOS los pares del pool si aplicáramos esta terna.
        pair_projected = dict(pair_counts)
        for a, b in combinations(sorted(combo), 2):
            key = _pair_key(a, b)
            pair_projected[key] = int(pair_projected.get(key, 0)) + 1
        pair_vals = [int(pair_projected.get(p, 0)) for p in all_pairs]
        pair_spread = (max(pair_vals) - min(pair_vals)) if pair_vals else 0
        # turn efectivo para desempate: compares ya hechas.
        step = len(prior_triples) if prior_triples is not None else int(turn)
        tie = (_hash_seed(f"{seed}|{step}|{'|'.join(combo)}")) & 0xFFFFFFFF
        score = (
            triple_reuse,  # primero agotar las 20 ternas posibles
            pair_max,  # no dejar un par hiper-frecuente
            pair_spread,  # pares lo más parejos posible
            pair_sum,
            user_penalty,
            user_spread,
            user_sum,
            global_penalty,
            global_spread,
            global_sum,
            tie,
        )
        ranked.append((score, combo))
    ranked.sort(key=lambda row: row[0])
    return list(ranked[0][1])


def campaign_methods_for_turn(
    assigned_method_ids: list[str] | tuple[str, ...] | None,
    turn: int,
    seed: str = "",
    cap: int = COMPARE_PARALLEL,
    *,
    user_counts: dict[str, int] | None = None,
    global_counts: dict[str, int] | None = None,
    used_triples: list[frozenset[str]] | None = None,
) -> list[str]:
    """Terna del turno: BIBD (10) y luego rotación continua (espejo front).

    - Primeras 10 compares freeze_six → plan BIBD (comparación total).
    - Después → greedy infinito: nuevas ternas/pares + topes de cantidad.
    ``turn`` solo baraja A/B/C; el progreso BIBD mira ``used_triples``.
    """
    assigned = [str(item).strip() for item in (assigned_method_ids or []) if item and str(item).strip()]
    pool = assigned if covers_freeze_six(assigned) else list(CANONICAL_COMPARE)
    triple = compare_triple_balanced(
        pool,
        turn,
        seed,
        user_counts=user_counts,
        global_counts=global_counts,
        used_triples=used_triples,
    )[: max(1, int(cap))]
    step = len(used_triples) if used_triples is not None else int(turn)
    return shuffle_methods(triple, f"{seed or 'elm'}-{step}")

CODEBOOK = [
    {"key": "participant_id", "desc": "Identificador interno del tester."},
    {"key": "first_name", "desc": "Nombre del tester (identidad; se confirma en la ficha)."},
    {"key": "last_name", "desc": "Apellido del tester."},
    {"key": "email", "desc": "Correo de contacto / clave de reingreso."},
    {"key": "dni", "desc": "Documento; clave de reingreso y confirmación de muestra."},
    {"key": "session_id", "desc": "Sesión de captura ligada al participante."},
    {"key": "query_id", "desc": "Ítem del banco gold (G01–G15, 10 sorteadas por tester) o consulta libre (L01, L02, …)."},
    {"key": "query", "desc": "Texto de la consulta (asignada o libre)."},
    {"key": "method_id", "desc": "Técnica o secuencia aplicada (oculta al tester)."},
    {"key": "eval_kind", "desc": "Instrumento del turno: compare (elección A/B/C) y, si hay puntaje, Likert sobre la elegida."},
    {"key": "likert_overall", "desc": "Puntaje global 1-5 (media de utilidad y completitud si no se pidió aparte)."},
    {"key": "likert_utilidad", "desc": "Ítem Likert utilidad 1-5 (sirve para hacer el trámite)."},
    {"key": "likert_claridad", "desc": "Ítem Likert claridad 1-5 (opcional; se rellena con overall)."},
    {"key": "likert_completitud", "desc": "Ítem Likert completitud 1-5 (requisitos, lugar, horario)."},
    {"key": "likert_confianza", "desc": "Ítem Likert confianza 1-5 (opcional; se rellena con overall)."},
    {"key": "compare_choice", "desc": "Etiqueta ciega A/B/C elegida."},
    {"key": "compare_winner_id", "desc": "Técnica ganadora en comparación ciega."},
    {"key": "justification", "desc": "Justificación corta de la elección A/B/C."},
    {"key": "tokens_in", "desc": "LAB/COMPARE: tokens de prompt enviados al LLM (puede incluir plantilla). NO es tokens_received de campaña salvo coincidencia. Ver prototipo/evaluation/METRICAS.md."},
    {"key": "tokens_out", "desc": "LAB/COMPARE: tokens de completion (respuesta del modelo). NO es el contexto reducido; ese es tokens_reduced_to. En campaña tokens_out SÍ es contexto S5. Ver METRICAS.md homónimos."},
    {"key": "latency_ms", "desc": "Tiempo de pared t=0→respuesta de esa técnica (= wall_ms / answer_from_t0_ms). NO es solo reduce_ms ni solo llm_ms. Glosario: prototipo/evaluation/METRICAS.md."},
    {"key": "retrieve_ms", "desc": "S4 compartido: ms desde t=0 (envío de la pregunta) hasta chunks listos. No es tiempo de S5. METRICAS.md."},
    {"key": "reduce_ms", "desc": "Costo procesacional de S5 aislado (ms de CPU de ESA técnica). No es espera total ni costo USD. METRICAS.md."},
    {"key": "reduce_done_from_t0_ms", "desc": "Espera t=0→contexto reducido listo (S4+S5). En campaña = retrieve_ms+reduce_ms. METRICAS.md."},
    {"key": "llm_send_from_t0_ms", "desc": "Espera t=0→despacho del prompt al LLM. No incluye generación. METRICAS.md."},
    {"key": "llm_ms", "desc": "S6 aislado hasta la respuesta. En compare es medido; en campaña es estimado. No es answer_from_t0_ms. METRICAS.md."},
    {"key": "answer_from_t0_ms", "desc": "Espera t=0→respuesta de esa técnica (S4+S5+S6). En compare = wall_ms. METRICAS.md."},
    {"key": "tokens_received", "desc": "Tokens del contexto S4 ANTES de comprimir (cantidad recibida). No es retrieved (n de chunks). METRICAS.md."},
    {"key": "tokens_reduced_to", "desc": "Tokens del contexto YA comprimido (salida S5). Usar este campo para alinear lab con campaña. METRICAS.md."},
    {"key": "tokens_cut", "desc": "Cantidad reducida: max(0, tokens_received - tokens_reduced_to). No es reduction (proporción). METRICAS.md."},
    {"key": "processing_speed_tok_s", "desc": "Velocidad de S5: tokens_received / (reduce_ms/1000). No es tokens/s del LLM. None si reduce_ms=0. METRICAS.md."},
    {"key": "cost_claude_usd", "desc": "USD estimado prompt+completion si S6 fuera Claude Sonnet (orden 2026). No es factura ni costo de CPU de S5. METRICAS.md."},
    {"key": "cost_groq_usd", "desc": "Mismos tokens tasados como Groq Llama 70B (producto). No implica que el turno se haya corrido en Groq. METRICAS.md."},
    {"key": "retrieved", "desc": "Cantidad de fragmentos S4."},
    {"key": "s4_fallback", "desc": "Si S4 cayó a fallback."},
    {"key": "kb_fingerprint", "desc": "Huella de la base de conocimiento."},
    {"key": "api_version", "desc": "Versión del contrato HTTP."},
    {"key": "at", "desc": "Timestamp UTC del turno."},
    {"key": "age_range", "desc": "Rango etario de la ficha de muestra."},
    {"key": "scope", "desc": "Ámbito: Posadas, interior de Misiones u otra provincia/país."},
    {"key": "study_link", "desc": "Vínculo con el estudio (independencia / universidad / autores / ElMisio)."},
    {"key": "tramite_experience", "desc": "Frecuencia de trámites en Misiones (12 meses)."},
    {"key": "chatbot_experience", "desc": "Hábito de uso de chatbots o IA de texto."},
    {"key": "host_cpu_pct", "desc": "CPU del host (%) al armar los brazos del compare. METRICAS.md §10."},
    {"key": "host_ram_pct", "desc": "RAM del host (%) en el mismo instante. METRICAS.md §10."},
    {"key": "process_rss_mb", "desc": "RSS del proceso API (MiB) al sample. METRICAS.md §10."},
    {"key": "ttft_ms", "desc": "Tiempo hasta respuesta LLM usable (con complete≈llm_ms). METRICAS.md §10."},
    {"key": "llm_tok_s", "desc": "Tokens de salida / segundo del LLM. METRICAS.md §10."},
    {"key": "llm_retry_count", "desc": "Reintentos HTTP 429/5xx del proveedor. METRICAS.md §10."},
    {"key": "llm_retry_backoff_ms", "desc": "Ms acumulados de backoff entre reintentos. METRICAS.md §10."},
    {"key": "cache_creation_input_tokens", "desc": "Tokens de escritura de prompt-cache Anthropic. METRICAS.md §10."},
    {"key": "cache_read_input_tokens", "desc": "Tokens de lectura de prompt-cache Anthropic. METRICAS.md §10."},
    {"key": "cost_claude_cache_usd", "desc": "USD del brazo incluyendo cache write/read. METRICAS.md §10."},
    {"key": "redis_evicted_keys", "desc": "Evictions acumuladas de Redis (INFO). METRICAS.md §10."},
    {"key": "redis_keyspace_hits", "desc": "Hits de keyspace Redis al sample. METRICAS.md §10."},
    {"key": "redis_keyspace_misses", "desc": "Misses de keyspace Redis al sample. METRICAS.md §10."},
    {"key": "client_rtt_ms", "desc": "RTT cliente→API medido en el navegador. METRICAS.md §10."},
    {"key": "dwell_ms", "desc": "Ms mirando A/B/C antes de confirmar la elección. METRICAS.md §10."},
    {"key": "compare_inflight", "desc": "Compares en vuelo al adquirir el cupo. METRICAS.md §10."},
    {"key": "compare_inflight_max", "desc": "Cupo máximo TESIS_COMPARE_MAX_INFLIGHT. METRICAS.md §10."},
    {"key": "s4_quality", "desc": "JSON de calidad S4 (RRF/ranks/scores por chunk). METRICAS.md §10."},
    {"key": "s4_score_max", "desc": "Mejor score RRF del top-k recuperado. METRICAS.md §10."},
    {"key": "s4_score_mean", "desc": "Media de scores RRF del top-k. METRICAS.md §10."},
    {"key": "s4_score_gap_12", "desc": "Gap RRF entre 1.º y 2.º chunk. METRICAS.md §10."},
    {"key": "human_faithfulness", "desc": "Likert 1–5 humano alineado a faithfulness RAGAS (default=confianza). METRICAS.md §10."},
    {"key": "human_answer_relevancy", "desc": "Likert 1–5 humano alineado a answer_relevancy (default=utilidad). METRICAS.md §10."},
    {"key": "human_context_precision", "desc": "Likert 1–5 humano alineado a context_precision (default=completitud). METRICAS.md §10."},
]


def empty_state() -> dict[str, Any]:
    return {
        "protocol": {
            "version": PROTOCOL_VERSION,
            "n_target": 30,
            "quota_likert": 0,
            "quota_compare": 30,
            "gold_per_session": GOLD_PER_SESSION,
            "inclusion": INCLUSION_TEXT,
            "exclusion": EXCLUSION_TEXT,
            "seed": "ELM-2026-09",
            "frozen": True,
            "kb_fingerprint": DEFAULT_KB_FINGERPRINT,
            "api_version": DEFAULT_API_VERSION,
        },
        "gold": [dict(item) for item in GOLD],
        "participants": [],
        "traces": [],
        "feedback": [],
        "snapshots": [],
        "snapshot_payloads": {},
        "pending_compare": {},
        "data_ledger": empty_ledger(),
        "current_id": "",
        "last_turn": None,
    }


def demo_state() -> dict[str, Any]:
    """Corte de ejemplo para el contenedor. No reemplaza un snapshot de tesis."""
    state = empty_state()
    fp = DEFAULT_KB_FINGERPRINT
    api = DEFAULT_API_VERSION
    state["current_id"] = "P-1008"
    state["participants"] = [
        _person(
            "P-1001",
            "T-18A3",
            "complete",
            "2026-08-28T14:01:00.000Z",
            {"age_range": "18-24", "role": "Estudiante", "tramite_experience": "Media", "chatbot_experience": "Alta", "device": "Notebook"},
            "likert",
            ["G01", "G02", "G03"],
            ["identity"],
            3,
        ),
        _person(
            "P-1002",
            "T-22B9",
            "complete",
            "2026-08-29T10:02:00.000Z",
            {"age_range": "25-34", "role": "Empleado público", "tramite_experience": "Alta", "chatbot_experience": "Media", "device": "Celular"},
            "compare",
            ["G01", "G04", "G06"],
            list(CANONICAL_COMPARE),
            3,
        ),
        _person(
            "P-1003",
            "T-31C4",
            "in_progress",
            "2026-09-01T09:10:00.000Z",
            {"age_range": "35-44", "role": "Docente", "tramite_experience": "Media", "chatbot_experience": "Baja", "device": "Notebook"},
            "likert",
            ["G02", "G03", "G05"],
            ["llmlingua2"],
            1,
        ),
        _person(
            "P-1004",
            "T-44D1",
            "complete",
            "2026-09-02T16:20:00.000Z",
            {"age_range": "18-24", "role": "Estudiante", "tramite_experience": "Baja", "chatbot_experience": "Alta", "device": "Celular"},
            "likert",
            ["G01", "G05", "G06"],
            ["rerank_then_truncate"],
            3,
        ),
        _person(
            "P-1005",
            "T-50E8",
            "excluded",
            "2026-09-03T12:00:00.000Z",
            {"age_range": "45-54", "role": "Particular", "tramite_experience": "Alta", "chatbot_experience": "Baja", "device": "Notebook"},
            "compare",
            ["G03", "G04", "G05"],
            list(CANONICAL_COMPARE),
            0,
            exclude="Sesión incompleta: menos de 10 consultas gold.",
        ),
        _person("P-1006", "T-61F2", "invited", None, None, None, [], [], 0),
        _person(
            "P-1007",
            "T-77G0",
            "complete",
            "2026-09-04T13:05:00.000Z",
            {"age_range": "25-34", "role": "Estudiante", "tramite_experience": "Media", "chatbot_experience": "Media", "device": "Notebook"},
            "compare",
            ["G02", "G03", "G06"],
            list(CANONICAL_COMPARE),
            3,
        ),
        _person("P-1008", "T-88H5", "in_progress", None, None, None, [], [], 0),
    ]
    state["traces"] = [
        _trace("TR-01", "P-1001", "G01", "¿Cómo tramito el DNI en RENAPER?", "identity", 1840, 220, 2100, 4, "likert", {"utilidad": 5, "claridad": 4, "completitud": 5, "confianza": 4, "overall": 5}, None, None, "2026-08-28T14:22:00.000Z", fp, api),
        _trace("TR-02", "P-1001", "G02", "¿Qué es el boleto estudiantil provincial?", "identity", 1620, 190, 1980, 3, "likert", {"utilidad": 4, "claridad": 4, "completitud": 3, "confianza": 4, "overall": 4}, None, None, "2026-08-28T14:40:00.000Z", fp, api),
        _trace("TR-03", "P-1001", "G03", "¿Dónde saco el certificado de domicilio?", "identity", 1410, 160, 1750, 3, "likert", {"utilidad": 4, "claridad": 5, "completitud": 4, "confianza": 4, "overall": 4}, None, None, "2026-08-28T14:58:00.000Z", fp, api),
        _trace("TR-04", "P-1002", "G01", "¿Cómo tramito el DNI en RENAPER?", "truncate_chars", 720, 180, 1320, 4, "compare", None, "A", "identity", "2026-08-29T10:30:00.000Z", fp, api),
        _trace("TR-05", "P-1002", "G04", "¿Cómo doy de alta el servicio de luz en EMSA y qué papeles necesito?", "pruning", 910, 170, 1540, 4, "compare", None, "B", "pruning", "2026-08-29T10:48:00.000Z", fp, api),
        _trace("TR-06", "P-1002", "G06", "¿Qué necesito para renovar la licencia de conducir?", "identity", 2010, 240, 2400, 5, "compare", None, "C", "identity", "2026-08-29T11:10:00.000Z", fp, api),
        _trace("TR-07", "P-1003", "G02", "¿Qué es el boleto estudiantil provincial?", "llmlingua2", 640, 150, 1680, 3, "likert", {"utilidad": 3, "claridad": 3, "completitud": 2, "confianza": 3, "overall": 3}, None, None, "2026-09-01T09:28:00.000Z", fp, api),
        _trace("TR-08", "P-1004", "G01", "¿Cómo tramito el DNI en RENAPER?", "rerank_then_truncate", 880, 200, 1460, 3, "likert", {"utilidad": 4, "claridad": 4, "completitud": 4, "confianza": 3, "overall": 4}, None, None, "2026-09-02T16:36:00.000Z", fp, api),
        _trace("TR-09", "P-1004", "G05", "¿Cómo saco un turno en un hospital público?", "rerank_then_truncate", 760, 140, 1390, 2, "likert", {"utilidad": 3, "claridad": 3, "completitud": 3, "confianza": 3, "overall": 3}, None, None, "2026-09-02T16:55:00.000Z", fp, api),
        _trace("TR-10", "P-1004", "G06", "¿Qué necesito para renovar la licencia de conducir?", "rerank_then_truncate", 990, 175, 1510, 3, "likert", {"utilidad": 4, "claridad": 4, "completitud": 3, "confianza": 4, "overall": 4}, None, None, "2026-09-02T17:12:00.000Z", fp, api),
        _trace("TR-11", "P-1007", "G02", "¿Qué es el boleto estudiantil provincial?", "llmlingua2", 610, 155, 1710, 3, "compare", None, "A", "identity", "2026-09-04T13:22:00.000Z", fp, api),
        _trace("TR-12", "P-1007", "G03", "¿Dónde saco el certificado de domicilio?", "compact", 540, 130, 1220, 3, "compare", None, "B", "compact", "2026-09-04T13:41:00.000Z", fp, api),
    ]
    state["feedback"] = [
        {
            "id": "F-01",
            "participant_id": "P-1001",
            "overall": 4,
            "failed": "A veces recorta el trámite a medias.",
            "missing": "Horarios de las oficinas.",
            "comment": "Útil para orientarse.",
            "submitted_at": "2026-08-28T15:12:00.000Z",
        },
        {
            "id": "F-02",
            "participant_id": "P-1002",
            "overall": 3,
            "failed": "La opción B era más corta pero menos clara.",
            "missing": "Enlaces oficiales.",
            "comment": "Prefiero respuestas completas.",
            "submitted_at": "2026-08-29T11:40:00.000Z",
        },
    ]
    return state


def _person(
    pid: str,
    code: str,
    status: str,
    consent_at: str | None,
    profile: dict[str, Any] | None,
    protocol: str | None,
    gold_ids: list[str],
    method_ids: list[str],
    index: int,
    exclude: str | None = None,
) -> dict[str, Any]:
    assigned = None
    if protocol:
        assigned = {
            "seed": f"ELM-2026-09-{pid.split('-')[-1]}",
            "protocol": protocol,
            "gold_query_ids": gold_ids,
            "method_ids": method_ids,
            "current_query_index": index,
        }
    return {
        "id": pid,
        "code": code,
        "status": status,
        "exclude_reason": exclude,
        "consent_at": consent_at,
        "protocol_version": PROTOCOL_VERSION if consent_at else None,
        "first_name": "",
        "last_name": "",
        "email": "",
        "dni": "",
        "profile": profile,
        "assigned": assigned,
        "created_at": consent_at or "2026-09-04T08:00:00.000Z",
    }


def _trace(
    tid: str,
    participant_id: str,
    query_id: str,
    query: str,
    method_id: str,
    tokens_in: int,
    tokens_out: int,
    latency_ms: int,
    retrieved: int,
    eval_kind: str,
    likert: dict[str, int] | None,
    compare_choice: str | None,
    compare_winner_id: str | None,
    at: str,
    fingerprint: str,
    api_version: str,
) -> dict[str, Any]:
    return {
        "id": tid,
        "session_id": f"S-{participant_id}-1",
        "participant_id": participant_id,
        "query_id": query_id,
        "query": query,
        "method_id": method_id,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "latency_ms": latency_ms,
        "retrieved": retrieved,
        "kb_fingerprint": fingerprint,
        "api_version": api_version,
        "eval_kind": eval_kind,
        "likert": likert,
        "compare_choice": compare_choice,
        "compare_winner_id": compare_winner_id,
        "justification": "",
        "s4_fallback": False,
        "at": at,
    }
