"""ALTER TABLE para columnas nuevas. create_all no modifica tablas existentes."""

from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


def _sql_type(dialect: str, kind: str) -> str:
    if kind == "int":
        return "INTEGER"
    if kind == "float":
        return "DOUBLE PRECISION" if dialect == "postgresql" else "FLOAT"
    if kind == "json":
        return "JSONB" if dialect == "postgresql" else "TEXT"
    if kind == "text":
        return "TEXT"
    if kind.startswith("str"):
        size = kind.split(":", 1)[1] if ":" in kind else "64"
        return f"VARCHAR({size})"
    return "TEXT"


TRACE_METRICS: dict[str, str] = {
    "retrieve_ms": "int",
    "reduce_ms": "int",
    "reduce_done_from_t0_ms": "int",
    "llm_send_from_t0_ms": "int",
    "llm_ms": "int",
    "answer_from_t0_ms": "int",
    "tokens_received": "int",
    "tokens_reduced_to": "int",
    "tokens_cut": "int",
    "processing_speed_tok_s": "float",
    "cost_claude_usd": "float",
    "cost_groq_usd": "float",
    "compression_ratio": "float",
    "metrics_json": "json",
}

RAGAS_SCORE_COLUMNS: dict[str, str] = {
    "tokens_pre": "int",
    "tokens_post": "int",
    "compression_ratio": "float",
    "tokens_in": "int",
    "tokens_out": "int",
    "t_comp_ms": "int",
    "t_inf_ms": "int",
    "retrieved_context": "json",
    "t_total_ms": "int",
    "cr_pct": "float",
    "oh_pct": "float",
    "cost_aux_usd": "float",
    "cost_claude_usd": "float",
    "cost_identity_claude_usd": "float",
    "delta_cost_usd": "float",
}

GOLD_COLUMNS: dict[str, str] = {
    "gold_answer": "text",
}

AUDIT_COLUMNS: dict[str, str] = {
    "actor": "str:120",
    "actor_kind": "str:24",
    "ip": "str:64",
    "user_agent": "str:300",
    "request_path": "str:200",
    "request_method": "str:16",
}


def ensure_columns(engine: Engine) -> None:
    dialect = engine.dialect.name
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    wanted = {
        "lab_traces": TRACE_METRICS,
        "lab_compare_arms": TRACE_METRICS,
        "lab_audit_log": AUDIT_COLUMNS,
        "lab_ragas_scores": RAGAS_SCORE_COLUMNS,
        "lab_gold_queries": GOLD_COLUMNS,
    }
    for table, columns in wanted.items():
        if table not in tables:
            continue
        existing = {col["name"] for col in inspector.get_columns(table)}
        for name, kind in columns.items():
            if name in existing:
                continue
            sql = f"ALTER TABLE {table} ADD COLUMN {name} {_sql_type(dialect, kind)}"
            with engine.begin() as conn:
                conn.execute(text(sql))
            existing.add(name)
    _ensure_indexes(engine, dialect, tables)


def _ensure_indexes(engine: Engine, dialect: str, tables: set[str]) -> None:
    statements: list[str] = []
    if "lab_audit_log" in tables:
        statements.extend(
            [
                "CREATE INDEX IF NOT EXISTS ix_audit_ip ON lab_audit_log (ip)",
                "CREATE INDEX IF NOT EXISTS ix_audit_actor ON lab_audit_log (actor)",
            ]
        )
    if "lab_ragas_scores" in tables:
        statements.extend(
            [
                "CREATE INDEX IF NOT EXISTS ix_ragas_conversation ON lab_ragas_scores (conversation_id)",
                "CREATE INDEX IF NOT EXISTS ix_ragas_run_technique ON lab_ragas_scores (run_id, technique_id)",
            ]
        )
    if "lab_arm_compute" in tables:
        statements.extend(
            [
                "CREATE INDEX IF NOT EXISTS ix_arm_compute_technique ON lab_arm_compute (technique_id)",
                "CREATE INDEX IF NOT EXISTS ix_arm_compute_kb ON lab_arm_compute (kb_fingerprint)",
                "CREATE INDEX IF NOT EXISTS ix_arm_compute_question ON lab_arm_compute (question_norm)",
            ]
        )
    if not statements:
        return
    with engine.begin() as conn:
        for sql in statements:
            try:
                conn.execute(text(sql))
            except Exception:
                continue
