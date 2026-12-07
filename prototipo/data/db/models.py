"""Tablas relacionales del laboratorio de tesis (PostgreSQL / SQLite)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

JsonType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class LabProtocol(Base):
    __tablename__ = "lab_protocol"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    n_target: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    quota_likert: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quota_compare: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    gold_per_session: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    inclusion: Mapped[str] = mapped_column(Text, nullable=False, default="")
    exclusion: Mapped[str] = mapped_column(Text, nullable=False, default="")
    seed: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    frozen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    kb_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    api_version: Mapped[str] = mapped_column(String(16), nullable=False, default="v1")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conversation_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    current_id: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    last_turn: Mapped[dict | None] = mapped_column(JsonType, nullable=True)
    cache_stats: Mapped[dict | None] = mapped_column(JsonType, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class LabGoldQuery(Base):
    __tablename__ = "lab_gold_queries"

    gold_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="General")
    difficulty: Mapped[str] = mapped_column(String(16), nullable=False, default="media")
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    expected_hint: Mapped[str] = mapped_column(Text, nullable=False, default="")
    gold_answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class LabParticipant(Base):
    __tablename__ = "lab_participants"

    participant_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="invited", index=True)
    exclude_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    consent_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    protocol_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    first_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    last_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    email: Mapped[str] = mapped_column(String(255), nullable=False, default="", index=True)
    dni: Mapped[str] = mapped_column(String(32), nullable=False, default="", index=True)
    age_range: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    role: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    scope: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    study_link: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    tramite_experience: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    chatbot_experience: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    device: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[str] = mapped_column(String(40), nullable=False, default="")

    assignment: Mapped["LabAssignment | None"] = relationship(
        back_populates="participant", cascade="all, delete-orphan", uselist=False
    )
    traces: Mapped[list["LabTrace"]] = relationship(back_populates="participant")
    quotas: Mapped["LabClientQuota | None"] = relationship(
        back_populates="participant", cascade="all, delete-orphan", uselist=False
    )


class LabAssignment(Base):
    __tablename__ = "lab_assignments"

    participant_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_participants.participant_id", ondelete="CASCADE"), primary_key=True
    )
    seed: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    protocol: Mapped[str] = mapped_column(String(32), nullable=False, default="compare")
    current_query_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    assigned_at: Mapped[str] = mapped_column(String(40), nullable=False, default="")

    participant: Mapped[LabParticipant] = relationship(back_populates="assignment")
    methods: Mapped[list["LabAssignmentMethod"]] = relationship(
        back_populates="assignment", cascade="all, delete-orphan", order_by="LabAssignmentMethod.position"
    )
    gold_items: Mapped[list["LabAssignmentGold"]] = relationship(
        back_populates="assignment", cascade="all, delete-orphan", order_by="LabAssignmentGold.position"
    )


class LabAssignmentMethod(Base):
    __tablename__ = "lab_assignment_methods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    participant_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_assignments.participant_id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    method_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    assignment: Mapped[LabAssignment] = relationship(back_populates="methods")

    __table_args__ = (UniqueConstraint("participant_id", "position", name="uq_assign_method_pos"),)


class LabAssignmentGold(Base):
    __tablename__ = "lab_assignment_gold"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    participant_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_assignments.participant_id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    gold_id: Mapped[str] = mapped_column(String(16), nullable=False)

    assignment: Mapped[LabAssignment] = relationship(back_populates="gold_items")

    __table_args__ = (UniqueConstraint("participant_id", "position", name="uq_assign_gold_pos"),)


class LabTrace(Base):
    __tablename__ = "lab_traces"
    __table_args__ = (
        Index("ix_traces_participant_at", "participant_id", "at"),
        Index("ix_traces_method", "method_id"),
        Index("ix_traces_eval_kind", "eval_kind"),
    )

    trace_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    session_id: Mapped[str] = mapped_column(String(48), nullable=False, default="")
    participant_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_participants.participant_id", ondelete="CASCADE"), nullable=False
    )
    query_id: Mapped[str | None] = mapped_column(String(16), nullable=True)
    query: Mapped[str] = mapped_column(Text, nullable=False, default="")
    answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    method_id: Mapped[str] = mapped_column(String(64), nullable=False, default="identity")
    tokens_in: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_out: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    retrieve_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reduce_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reduce_done_from_t0_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    llm_send_from_t0_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    llm_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    answer_from_t0_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_received: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_reduced_to: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_cut: Mapped[int | None] = mapped_column(Integer, nullable=True)
    processing_speed_tok_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_claude_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_groq_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    compression_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    metrics_json: Mapped[dict | None] = mapped_column(JsonType, nullable=True)
    retrieved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    kb_fingerprint: Mapped[str | None] = mapped_column(String(128), nullable=True)
    api_version: Mapped[str | None] = mapped_column(String(16), nullable=True)
    eval_kind: Mapped[str | None] = mapped_column(String(24), nullable=True)
    likert_utilidad: Mapped[int | None] = mapped_column(Integer, nullable=True)
    likert_claridad: Mapped[int | None] = mapped_column(Integer, nullable=True)
    likert_completitud: Mapped[int | None] = mapped_column(Integer, nullable=True)
    likert_confianza: Mapped[int | None] = mapped_column(Integer, nullable=True)
    likert_overall: Mapped[int | None] = mapped_column(Integer, nullable=True)
    compare_choice: Mapped[str | None] = mapped_column(String(8), nullable=True)
    compare_winner_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    justification: Mapped[str] = mapped_column(Text, nullable=False, default="")
    s4_fallback: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    at: Mapped[str] = mapped_column(String(40), nullable=False, default="")

    participant: Mapped[LabParticipant] = relationship(back_populates="traces")


class LabCompareRun(Base):
    __tablename__ = "lab_compare_runs"
    __table_args__ = (Index("ix_compare_runs_conversation", "conversation_id"),)

    run_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    participant_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("lab_participants.participant_id", ondelete="SET NULL"), nullable=True
    )
    query: Mapped[str] = mapped_column(Text, nullable=False, default="")
    query_hash: Mapped[str] = mapped_column(String(32), nullable=False, default="", index=True)
    retrieved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    kb_fingerprint: Mapped[str | None] = mapped_column(String(128), nullable=True)
    s4_fallback: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    choice: Mapped[str | None] = mapped_column(String(8), nullable=True)
    winner_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    at: Mapped[str] = mapped_column(String(40), nullable=False, default="")

    arms: Mapped[list["LabCompareArm"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="LabCompareArm.position"
    )


class LabCompareArm(Base):
    __tablename__ = "lab_compare_arms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        String(48), ForeignKey("lab_compare_runs.run_id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(8), nullable=False)
    technique_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tokens_in: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_out: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    retrieve_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reduce_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reduce_done_from_t0_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    llm_send_from_t0_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    llm_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    answer_from_t0_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_received: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_reduced_to: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_cut: Mapped[int | None] = mapped_column(Integer, nullable=True)
    processing_speed_tok_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_claude_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_groq_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    compression_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    metrics_json: Mapped[dict | None] = mapped_column(JsonType, nullable=True)

    run: Mapped[LabCompareRun] = relationship(back_populates="arms")

    __table_args__ = (UniqueConstraint("run_id", "label", name="uq_compare_arm_label"),)


class LabCompareChoice(Base):
    __tablename__ = "lab_compare_choices"

    choice_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    participant_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("lab_participants.participant_id", ondelete="SET NULL"), nullable=True
    )
    choice: Mapped[str] = mapped_column(String(8), nullable=False)
    winner_id: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[str | None] = mapped_column(
        String(48), ForeignKey("lab_compare_runs.run_id", ondelete="SET NULL"), nullable=True
    )
    at: Mapped[str] = mapped_column(String(40), nullable=False, default="")


class LabPendingBlind(Base):
    __tablename__ = "lab_pending_blind"

    conversation_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    participant_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    question: Mapped[str] = mapped_column(Text, nullable=False, default="")
    retrieved: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    blind: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    answers: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    at: Mapped[str] = mapped_column(String(40), nullable=False, default="")


class LabFeedback(Base):
    __tablename__ = "lab_feedback"

    feedback_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    participant_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_participants.participant_id", ondelete="CASCADE"), nullable=False, index=True
    )
    overall: Mapped[int] = mapped_column(Integer, nullable=False)
    failed: Mapped[str] = mapped_column(Text, nullable=False, default="")
    missing: Mapped[str] = mapped_column(Text, nullable=False, default="")
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    submitted_at: Mapped[str] = mapped_column(String(40), nullable=False, default="")


class LabClientQuota(Base):
    __tablename__ = "lab_client_quotas"

    participant_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_participants.participant_id", ondelete="CASCADE"), primary_key=True
    )
    n_responses: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_compare_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_choices: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_likert: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    gold_done: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    gold_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quota_compare: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    remaining_gold: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    remaining_compare: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[str] = mapped_column(String(40), nullable=False, default="")

    participant: Mapped[LabParticipant] = relationship(back_populates="quotas")


class LabTechniqueStat(Base):
    __tablename__ = "lab_technique_stats"

    method_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    n_assigned: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_shown: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_selected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_responses: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class LabQueryIndex(Base):
    __tablename__ = "lab_query_index"

    query_hash: Mapped[str] = mapped_column(String(32), primary_key=True)
    text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    n_hits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_compare: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    by_technique: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    last_at: Mapped[str] = mapped_column(String(40), nullable=False, default="")

    __table_args__ = (Index("ix_query_index_hits", "n_hits"),)


class LabSnapshot(Base):
    __tablename__ = "lab_snapshots"

    snapshot_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    meta: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False, default="")


class LabSnapshotPayload(Base):
    __tablename__ = "lab_snapshot_payloads"

    snapshot_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("lab_snapshots.snapshot_id", ondelete="CASCADE"), primary_key=True
    )
    payload: Mapped[str] = mapped_column(Text, nullable=False)


class LabAuditLog(Base):
    __tablename__ = "lab_audit_log"
    __table_args__ = (
        Index("ix_audit_at", "at"),
        Index("ix_audit_entity", "entity", "entity_id"),
        Index("ix_audit_participant", "participant_id"),
        Index("ix_audit_action", "action"),
        Index("ix_audit_ip", "ip"),
        Index("ix_audit_actor", "actor"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    entity: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    participant_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    actor: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    actor_kind: Mapped[str] = mapped_column(String(24), nullable=False, default="system")
    ip: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    user_agent: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    request_path: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    request_method: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    before_json: Mapped[dict | None] = mapped_column(JsonType, nullable=True)
    after_json: Mapped[dict | None] = mapped_column(JsonType, nullable=True)
    extra: Mapped[dict | None] = mapped_column(JsonType, nullable=True)


class LabBlockedIp(Base):
    __tablename__ = "lab_blocked_ips"

    ip: Mapped[str] = mapped_column(String(64), primary_key=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    created_at: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    last_hit_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class LabArmCompute(Base):
    """Snapshot durable de cómputo de servidor S4/S5 (sin Likert/rating)."""

    __tablename__ = "lab_arm_compute"
    __table_args__ = (
        Index("ix_arm_compute_technique", "technique_id"),
        Index("ix_arm_compute_kb", "kb_fingerprint"),
        Index("ix_arm_compute_question", "question_norm"),
    )

    arm_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    technique_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    kb_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False, default="-")
    question_norm: Mapped[str] = mapped_column(Text, nullable=False, default="")
    computed_at: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    record_json: Mapped[dict] = mapped_column(JsonType, nullable=False, default=dict)


class LabRagasScore(Base):
    """Análisis no humano (RAGAS): una fila = técnica × pregunta × corrida.

    Tabla canónica para miles de preguntas; no vive en el dict de estado del lab
    para no inflar cada mutate. Consultas/agregados van por SQL.
    """


    __tablename__ = "lab_ragas_scores"
    __table_args__ = (
        UniqueConstraint("run_id", "technique_id", name="uq_ragas_run_technique"),
        Index("ix_ragas_technique", "technique_id"),
        Index("ix_ragas_status", "status"),
        Index("ix_ragas_query_hash", "query_hash"),
        Index("ix_ragas_technique_status", "technique_id", "status"),
        Index("ix_ragas_at", "at"),
        Index("ix_ragas_conversation", "conversation_id"),
        Index("ix_ragas_run_technique", "run_id", "technique_id"),
    )

    score_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    query_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    query_hash: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    technique_id: Mapped[str] = mapped_column(String(64), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    question: Mapped[str] = mapped_column(Text, nullable=False, default="")
    answer: Mapped[str] = mapped_column(Text, nullable=False, default="")
    compressed_context: Mapped[str] = mapped_column(Text, nullable=False, default="")
    gold_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="es2024ragas")
    judge_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    faithfulness: Mapped[float | None] = mapped_column(Float, nullable=True)
    answer_relevancy: Mapped[float | None] = mapped_column(Float, nullable=True)
    context_precision: Mapped[float | None] = mapped_column(Float, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    extras: Mapped[dict | None] = mapped_column(JsonType, nullable=True)
    participant_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    conversation_id: Mapped[str | None] = mapped_column(String(48), nullable=True)
    kb_fingerprint: Mapped[str | None] = mapped_column(String(128), nullable=True)
    trace_id: Mapped[str | None] = mapped_column(String(48), nullable=True)
    compare_run_id: Mapped[str | None] = mapped_column(String(48), nullable=True)
    tokens_pre: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_post: Mapped[int | None] = mapped_column(Integer, nullable=True)
    compression_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    tokens_in: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_out: Mapped[int | None] = mapped_column(Integer, nullable=True)
    t_comp_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    t_inf_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retrieved_context: Mapped[list | None] = mapped_column(JsonType, nullable=True)
    t_total_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cr_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    oh_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_aux_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_claude_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    cost_identity_claude_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    delta_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    at: Mapped[str] = mapped_column(String(40), nullable=False, default="")
