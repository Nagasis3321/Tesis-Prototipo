"""Espacios de nombres Redis-like. Un dominio = un prefijo."""

PREFIX = "tesis"

HOT_STATS = f"{PREFIX}:hot:stats"
HOT_BUNDLE = f"{PREFIX}:hot:bundle"
HOT_SESSION = f"{PREFIX}:hot:session"
COMPARE_BLIND = f"{PREFIX}:compare:blind"
COMPARE_META = f"{PREFIX}:compare:meta"
COMPARE_RUN = f"{PREFIX}:compare:run"
QUOTA = f"{PREFIX}:quota"
TECH_ASSIGN = f"{PREFIX}:tech:assign"
TECH_LEDGER = f"{PREFIX}:tech:ledger"
FREQ = f"{PREFIX}:freq"
ANSWER = f"{PREFIX}:answer"
S4 = f"{PREFIX}:s4"
S5 = f"{PREFIX}:s5"
CONV_SEQ = f"{PREFIX}:seq:conversation"
CACHE_HITS = f"{PREFIX}:cache:hits"
CACHE_MISSES = f"{PREFIX}:cache:misses"
INSIGHTS = f"{PREFIX}:hot:insights"
RATING = f"{PREFIX}:rating"
AUTH_REFRESH = f"{PREFIX}:auth:refresh"
FREQ_TOP = f"{PREFIX}:freq:top"


def hot_bundle(revision: int) -> str:
    return f"{HOT_BUNDLE}:{revision}"


def hot_stats(revision: int) -> str:
    return f"{HOT_STATS}:{revision}"


def hot_session(participant_id: str, revision: int) -> str:
    return f"{HOT_SESSION}:{participant_id}:{revision}"


def compare_blind(conversation_id: str) -> str:
    return f"{COMPARE_BLIND}:{conversation_id}"


def compare_meta(conversation_id: str) -> str:
    return f"{COMPARE_META}:{conversation_id}"


def compare_run(run_id: str) -> str:
    return f"{COMPARE_RUN}:{run_id}"


def quota(participant_id: str) -> str:
    return f"{QUOTA}:{participant_id}"


def tech_assign(participant_id: str) -> str:
    return f"{TECH_ASSIGN}:{participant_id}"


def tech_last(method_id: str) -> str:
    return f"{TECH_LEDGER}:last:{method_id}"


def frequent(query_hash: str) -> str:
    return f"{FREQ}:{query_hash}"


def answer(query_hash: str, technique_id: str, kb_fingerprint: str) -> str:
    return f"{ANSWER}:{query_hash}:{technique_id}:{kb_fingerprint or '-'}"


def s4_candidates(query_hash: str, kb_fingerprint: str) -> str:
    return f"{S4}:{query_hash}:{kb_fingerprint or '-'}"


def s5_reduced(digest: str) -> str:
    return f"{S5}:{digest}"


def insights(revision: int) -> str:
    return f"{INSIGHTS}:{revision}"


def rating(conversation_id: str) -> str:
    return f"{RATING}:{conversation_id}"


def auth_refresh(jti: str) -> str:
    return f"{AUTH_REFRESH}:{jti}"


# Prefijos revision-scoped: se invalidan acotados tras bump_revision (no FLUSHDB).
HOT_REVISION_PREFIXES = (
    f"{HOT_BUNDLE}:",
    f"{HOT_STATS}:",
    f"{HOT_SESSION}:",
    f"{INSIGHTS}:",
)
