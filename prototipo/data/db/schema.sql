-- Esquema del laboratorio de tesis (PostgreSQL 15+).
-- En runtime SQLAlchemy hace create_all; este archivo documenta el modelo para el VPS.
-- Base: tesis_lab

CREATE TABLE IF NOT EXISTS lab_protocol (
    id INTEGER PRIMARY KEY,
    version VARCHAR(32) NOT NULL,
    n_target INTEGER NOT NULL DEFAULT 30,
    quota_likert INTEGER NOT NULL DEFAULT 0,
    quota_compare INTEGER NOT NULL DEFAULT 30,
    gold_per_session INTEGER NOT NULL DEFAULT 10,
    inclusion TEXT NOT NULL DEFAULT '',
    exclusion TEXT NOT NULL DEFAULT '',
    seed VARCHAR(64) NOT NULL DEFAULT '',
    frozen BOOLEAN NOT NULL DEFAULT TRUE,
    kb_fingerprint VARCHAR(128) NOT NULL DEFAULT '',
    api_version VARCHAR(16) NOT NULL DEFAULT 'v1',
    revision INTEGER NOT NULL DEFAULT 0,
    conversation_seq INTEGER NOT NULL DEFAULT 1000,
    current_id VARCHAR(32) NOT NULL DEFAULT '',
    last_turn JSONB,
    cache_stats JSONB,
    updated_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS lab_gold_queries (
    gold_id VARCHAR(16) PRIMARY KEY,
    category VARCHAR(64) NOT NULL,
    difficulty VARCHAR(16) NOT NULL,
    prompt TEXT NOT NULL,
    expected_hint TEXT NOT NULL DEFAULT '',
    position INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS lab_participants (
    participant_id VARCHAR(32) PRIMARY KEY,
    code VARCHAR(32) NOT NULL DEFAULT '',
    status VARCHAR(24) NOT NULL DEFAULT 'invited',
    exclude_reason TEXT,
    consent_at VARCHAR(40),
    protocol_version VARCHAR(32),
    first_name VARCHAR(120) NOT NULL DEFAULT '',
    last_name VARCHAR(120) NOT NULL DEFAULT '',
    email VARCHAR(255) NOT NULL DEFAULT '',
    dni VARCHAR(32) NOT NULL DEFAULT '',
    age_range VARCHAR(32) NOT NULL DEFAULT '',
    role VARCHAR(64) NOT NULL DEFAULT '',
    scope VARCHAR(120) NOT NULL DEFAULT '',
    study_link VARCHAR(120) NOT NULL DEFAULT '',
    tramite_experience VARCHAR(64) NOT NULL DEFAULT '',
    chatbot_experience VARCHAR(64) NOT NULL DEFAULT '',
    device VARCHAR(64) NOT NULL DEFAULT '',
    created_at VARCHAR(40) NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_lab_participants_status ON lab_participants (status);
CREATE INDEX IF NOT EXISTS ix_lab_participants_email ON lab_participants (email);
CREATE INDEX IF NOT EXISTS ix_lab_participants_dni ON lab_participants (dni);

CREATE TABLE IF NOT EXISTS lab_assignments (
    participant_id VARCHAR(32) PRIMARY KEY REFERENCES lab_participants (participant_id) ON DELETE CASCADE,
    seed VARCHAR(128) NOT NULL DEFAULT '',
    protocol VARCHAR(32) NOT NULL DEFAULT 'compare',
    current_query_index INTEGER NOT NULL DEFAULT 0,
    assigned_at VARCHAR(40) NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS lab_assignment_methods (
    id SERIAL PRIMARY KEY,
    participant_id VARCHAR(32) NOT NULL REFERENCES lab_assignments (participant_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    method_id VARCHAR(64) NOT NULL,
    UNIQUE (participant_id, position)
);
CREATE INDEX IF NOT EXISTS ix_assign_methods_method ON lab_assignment_methods (method_id);

CREATE TABLE IF NOT EXISTS lab_assignment_gold (
    id SERIAL PRIMARY KEY,
    participant_id VARCHAR(32) NOT NULL REFERENCES lab_assignments (participant_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    gold_id VARCHAR(16) NOT NULL,
    UNIQUE (participant_id, position)
);

CREATE TABLE IF NOT EXISTS lab_traces (
    trace_id VARCHAR(48) PRIMARY KEY,
    session_id VARCHAR(48) NOT NULL DEFAULT '',
    participant_id VARCHAR(32) NOT NULL REFERENCES lab_participants (participant_id) ON DELETE CASCADE,
    query_id VARCHAR(16),
    query TEXT NOT NULL DEFAULT '',
    answer TEXT NOT NULL DEFAULT '',
    method_id VARCHAR(64) NOT NULL DEFAULT 'identity',
    tokens_in INTEGER,
    tokens_out INTEGER,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    retrieve_ms INTEGER,
    reduce_ms INTEGER,
    reduce_done_from_t0_ms INTEGER,
    llm_send_from_t0_ms INTEGER,
    llm_ms INTEGER,
    answer_from_t0_ms INTEGER,
    tokens_received INTEGER,
    tokens_reduced_to INTEGER,
    tokens_cut INTEGER,
    processing_speed_tok_s DOUBLE PRECISION,
    cost_claude_usd DOUBLE PRECISION,
    cost_groq_usd DOUBLE PRECISION,
    compression_ratio DOUBLE PRECISION,
    metrics_json JSONB,
    retrieved INTEGER NOT NULL DEFAULT 0,
    kb_fingerprint VARCHAR(128),
    api_version VARCHAR(16),
    eval_kind VARCHAR(24),
    likert_utilidad INTEGER,
    likert_claridad INTEGER,
    likert_completitud INTEGER,
    likert_confianza INTEGER,
    likert_overall INTEGER,
    compare_choice VARCHAR(8),
    compare_winner_id VARCHAR(64),
    justification TEXT NOT NULL DEFAULT '',
    s4_fallback BOOLEAN NOT NULL DEFAULT FALSE,
    at VARCHAR(40) NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_traces_participant_at ON lab_traces (participant_id, at);
CREATE INDEX IF NOT EXISTS ix_traces_method ON lab_traces (method_id);

CREATE TABLE IF NOT EXISTS lab_compare_runs (
    run_id VARCHAR(48) PRIMARY KEY,
    conversation_id VARCHAR(48) NOT NULL,
    participant_id VARCHAR(32) REFERENCES lab_participants (participant_id) ON DELETE SET NULL,
    query TEXT NOT NULL DEFAULT '',
    query_hash VARCHAR(32) NOT NULL DEFAULT '',
    retrieved INTEGER NOT NULL DEFAULT 0,
    kb_fingerprint VARCHAR(128),
    s4_fallback BOOLEAN NOT NULL DEFAULT FALSE,
    choice VARCHAR(8),
    winner_id VARCHAR(64),
    at VARCHAR(40) NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_compare_runs_conversation ON lab_compare_runs (conversation_id);
CREATE INDEX IF NOT EXISTS ix_compare_runs_hash ON lab_compare_runs (query_hash);

CREATE TABLE IF NOT EXISTS lab_compare_arms (
    id SERIAL PRIMARY KEY,
    run_id VARCHAR(48) NOT NULL REFERENCES lab_compare_runs (run_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    label VARCHAR(8) NOT NULL,
    technique_id VARCHAR(64) NOT NULL,
    answer TEXT NOT NULL DEFAULT '',
    tokens_in INTEGER,
    tokens_out INTEGER,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    retrieve_ms INTEGER,
    reduce_ms INTEGER,
    reduce_done_from_t0_ms INTEGER,
    llm_send_from_t0_ms INTEGER,
    llm_ms INTEGER,
    answer_from_t0_ms INTEGER,
    tokens_received INTEGER,
    tokens_reduced_to INTEGER,
    tokens_cut INTEGER,
    processing_speed_tok_s DOUBLE PRECISION,
    cost_claude_usd DOUBLE PRECISION,
    cost_groq_usd DOUBLE PRECISION,
    compression_ratio DOUBLE PRECISION,
    metrics_json JSONB,
    UNIQUE (run_id, label)
);

CREATE TABLE IF NOT EXISTS lab_compare_choices (
    choice_id VARCHAR(48) PRIMARY KEY,
    conversation_id VARCHAR(48) NOT NULL,
    participant_id VARCHAR(32) REFERENCES lab_participants (participant_id) ON DELETE SET NULL,
    choice VARCHAR(8) NOT NULL,
    winner_id VARCHAR(64) NOT NULL,
    run_id VARCHAR(48) REFERENCES lab_compare_runs (run_id) ON DELETE SET NULL,
    at VARCHAR(40) NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS lab_pending_blind (
    conversation_id VARCHAR(48) PRIMARY KEY,
    participant_id VARCHAR(32),
    question TEXT NOT NULL DEFAULT '',
    retrieved INTEGER NOT NULL DEFAULT 0,
    blind JSONB NOT NULL DEFAULT '{}'::jsonb,
    answers JSONB NOT NULL DEFAULT '{}'::jsonb,
    at VARCHAR(40) NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS lab_feedback (
    feedback_id VARCHAR(48) PRIMARY KEY,
    participant_id VARCHAR(32) NOT NULL REFERENCES lab_participants (participant_id) ON DELETE CASCADE,
    overall INTEGER NOT NULL,
    failed TEXT NOT NULL DEFAULT '',
    missing TEXT NOT NULL DEFAULT '',
    comment TEXT NOT NULL DEFAULT '',
    submitted_at VARCHAR(40) NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS lab_client_quotas (
    participant_id VARCHAR(32) PRIMARY KEY REFERENCES lab_participants (participant_id) ON DELETE CASCADE,
    n_responses INTEGER NOT NULL DEFAULT 0,
    n_compare_runs INTEGER NOT NULL DEFAULT 0,
    n_choices INTEGER NOT NULL DEFAULT 0,
    n_likert INTEGER NOT NULL DEFAULT 0,
    gold_done INTEGER NOT NULL DEFAULT 0,
    gold_total INTEGER NOT NULL DEFAULT 0,
    quota_compare INTEGER NOT NULL DEFAULT 0,
    remaining_gold INTEGER NOT NULL DEFAULT 0,
    remaining_compare INTEGER NOT NULL DEFAULT 0,
    updated_at VARCHAR(40) NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS lab_technique_stats (
    method_id VARCHAR(64) PRIMARY KEY,
    n_assigned INTEGER NOT NULL DEFAULT 0,
    n_shown INTEGER NOT NULL DEFAULT 0,
    n_selected INTEGER NOT NULL DEFAULT 0,
    n_responses INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS lab_query_index (
    query_hash VARCHAR(32) PRIMARY KEY,
    text TEXT NOT NULL DEFAULT '',
    n_hits INTEGER NOT NULL DEFAULT 0,
    n_compare INTEGER NOT NULL DEFAULT 0,
    by_technique JSONB NOT NULL DEFAULT '{}'::jsonb,
    last_at VARCHAR(40) NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS lab_snapshots (
    snapshot_id VARCHAR(32) PRIMARY KEY,
    meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at VARCHAR(40) NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS lab_snapshot_payloads (
    snapshot_id VARCHAR(32) PRIMARY KEY REFERENCES lab_snapshots (snapshot_id) ON DELETE CASCADE,
    payload TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lab_audit_log (
    id SERIAL PRIMARY KEY,
    at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    action VARCHAR(24) NOT NULL,
    entity VARCHAR(48) NOT NULL,
    entity_id VARCHAR(64) NOT NULL DEFAULT '',
    participant_id VARCHAR(32),
    actor VARCHAR(120) NOT NULL DEFAULT '',
    actor_kind VARCHAR(24) NOT NULL DEFAULT 'system',
    ip VARCHAR(64) NOT NULL DEFAULT '',
    user_agent VARCHAR(300) NOT NULL DEFAULT '',
    request_path VARCHAR(200) NOT NULL DEFAULT '',
    request_method VARCHAR(16) NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    before_json JSONB,
    after_json JSONB,
    extra JSONB
);
CREATE INDEX IF NOT EXISTS ix_audit_at ON lab_audit_log (at);
CREATE INDEX IF NOT EXISTS ix_audit_entity ON lab_audit_log (entity, entity_id);
CREATE INDEX IF NOT EXISTS ix_audit_participant ON lab_audit_log (participant_id);
CREATE INDEX IF NOT EXISTS ix_audit_action ON lab_audit_log (action);
CREATE INDEX IF NOT EXISTS ix_audit_ip ON lab_audit_log (ip);
CREATE INDEX IF NOT EXISTS ix_audit_actor ON lab_audit_log (actor);

CREATE TABLE IF NOT EXISTS lab_blocked_ips (
    ip VARCHAR(64) PRIMARY KEY,
    reason TEXT NOT NULL DEFAULT '',
    created_by VARCHAR(120) NOT NULL DEFAULT '',
    created_at VARCHAR(40) NOT NULL DEFAULT '',
    last_hit_at TIMESTAMPTZ
);

-- Análisis no humano (RAGAS). Canónico para ≥1000 preguntas × técnicas.
CREATE TABLE IF NOT EXISTS lab_ragas_scores (
    score_id VARCHAR(64) PRIMARY KEY,
    run_id VARCHAR(64) NOT NULL,
    query_id VARCHAR(64),
    query_hash VARCHAR(32) NOT NULL DEFAULT '',
    technique_id VARCHAR(64) NOT NULL,
    order_index INTEGER NOT NULL DEFAULT 0,
    question TEXT NOT NULL DEFAULT '',
    answer TEXT NOT NULL DEFAULT '',
    compressed_context TEXT NOT NULL DEFAULT '',
    gold_answer TEXT,
    status VARCHAR(16) NOT NULL DEFAULT 'pending',
    source VARCHAR(64) NOT NULL DEFAULT 'es2024ragas',
    judge_model VARCHAR(128),
    faithfulness DOUBLE PRECISION,
    answer_relevancy DOUBLE PRECISION,
    context_precision DOUBLE PRECISION,
    reason TEXT,
    extras JSONB,
    participant_id VARCHAR(32),
    conversation_id VARCHAR(48),
    kb_fingerprint VARCHAR(128),
    trace_id VARCHAR(48),
    compare_run_id VARCHAR(48),
    tokens_pre INTEGER,
    tokens_post INTEGER,
    compression_ratio DOUBLE PRECISION,
    tokens_in INTEGER,
    tokens_out INTEGER,
    t_comp_ms INTEGER,
    t_inf_ms INTEGER,
    at VARCHAR(40) NOT NULL DEFAULT '',
    UNIQUE (run_id, technique_id)
);
CREATE INDEX IF NOT EXISTS ix_ragas_technique ON lab_ragas_scores (technique_id);
CREATE INDEX IF NOT EXISTS ix_ragas_status ON lab_ragas_scores (status);
CREATE INDEX IF NOT EXISTS ix_ragas_query_hash ON lab_ragas_scores (query_hash);
CREATE INDEX IF NOT EXISTS ix_ragas_technique_status ON lab_ragas_scores (technique_id, status);
CREATE INDEX IF NOT EXISTS ix_ragas_run ON lab_ragas_scores (run_id);
CREATE INDEX IF NOT EXISTS ix_ragas_at ON lab_ragas_scores (at);
