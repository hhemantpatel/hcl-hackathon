-- AI-C agents (owner: Hemant), PS 3.9 guardrails G1-G8. Run after schema.sql (needs claims, policies).
-- Does NOT need pgvector: the agents only READ the knowledge base through AI-B's search.
-- Kept in its own file so a teammate can load the journey without the stretch goal.

DROP TABLE IF EXISTS agent_messages, decision_proposals, agent_steps, agent_runs, agent_switches,
  claim_bill_items, claim_details CASCADE;

-- What the claim is about: the eligibility agent needs it to know if a waiting period applies.
-- (Claims from the claim form get no row here: the agent then says "diagnosis unknown" and asks a human.)
CREATE TABLE claim_details (
    claim_id INTEGER PRIMARY KEY REFERENCES claims (id),
    diagnosis VARCHAR(200) NOT NULL,
    pre_existing BOOLEAN NOT NULL        -- TRUE = the condition was declared at purchase
);

-- The hospital bill, line by line. The eligibility agent deducts the non-payable lines.
CREATE TABLE claim_bill_items (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    claim_id INTEGER NOT NULL REFERENCES claims (id),
    item VARCHAR(200) NOT NULL,
    category VARCHAR(15) NOT NULL
        CHECK (category IN ('ROOM', 'PROCEDURE', 'MEDICINE', 'INVESTIGATION', 'CONSUMABLE')),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0)
);

-- G8 kill switch: one row for ALL agents, one per agent. enabled = FALSE pauses it.
CREATE TABLE agent_switches (
    agent VARCHAR(12) PRIMARY KEY CHECK (agent IN ('ALL', 'INTAKE', 'ELIGIBILITY', 'RENEWAL')),
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    changed_by INTEGER,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
INSERT INTO agent_switches (agent) VALUES ('ALL'), ('INTAKE'), ('ELIGIBILITY'), ('RENEWAL');

-- One row per orchestrator run (one goal handled by one specialist).
-- user ids carry no foreign key on purpose, like audit_log: the history must outlive an account.
CREATE TABLE agent_runs (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    agent VARCHAR(12) NOT NULL CHECK (agent IN ('INTAKE', 'ELIGIBILITY', 'RENEWAL')),
    goal VARCHAR(20) NOT NULL,
    claim_id INTEGER REFERENCES claims (id),
    status VARCHAR(10) NOT NULL DEFAULT 'RUNNING' CHECK (status IN ('RUNNING', 'DONE', 'BLOCKED', 'FAILED')),
    summary TEXT NOT NULL DEFAULT '',
    started_by INTEGER,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ
);
CREATE INDEX ix_agent_runs_claim ON agent_runs (claim_id);

-- G5 + G6: every step of every run, with its reason, inputs, sources and confidence.
-- Append only: the trigger below refuses UPDATE, DELETE and TRUNCATE, even for the app's own login.
CREATE TABLE agent_steps (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id INTEGER NOT NULL REFERENCES agent_runs (id),
    step_no INTEGER NOT NULL,
    agent VARCHAR(12) NOT NULL CHECK (agent IN ('ORCHESTRATOR', 'INTAKE', 'ELIGIBILITY', 'RENEWAL', 'STAFF')),
    tool VARCHAR(30) NOT NULL,
    input TEXT NOT NULL,
    output TEXT NOT NULL,
    status VARCHAR(10) NOT NULL CHECK (status IN ('OK', 'BLOCKED')),
    guardrail VARCHAR(2) CHECK (guardrail ~ '^G[1-8]$'),   -- which guardrail stopped or flagged it
    reason TEXT NOT NULL,
    sources TEXT NOT NULL DEFAULT '',
    confidence NUMERIC(3, 2) CHECK (confidence BETWEEN 0 AND 1),
    approver INTEGER,                                      -- set on the step where a person decided
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (run_id, step_no),
    CHECK (status <> 'BLOCKED' OR guardrail IS NOT NULL)   -- a blocked step always names its guardrail
);

CREATE OR REPLACE FUNCTION agent_steps_are_append_only() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'agent_steps is an audit log: rows cannot be changed or deleted';
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER agent_steps_no_change BEFORE UPDATE OR DELETE ON agent_steps
    FOR EACH ROW EXECUTE FUNCTION agent_steps_are_append_only();
CREATE TRIGGER agent_steps_no_truncate BEFORE TRUNCATE ON agent_steps
    FOR EACH STATEMENT EXECUTE FUNCTION agent_steps_are_append_only();

-- G2: the approval queue. An agent only INSERTs here; a person with the right role decides.
CREATE TABLE decision_proposals (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    claim_id INTEGER NOT NULL REFERENCES claims (id),
    run_id INTEGER NOT NULL REFERENCES agent_runs (id),
    proposed_decision VARCHAR(7) NOT NULL CHECK (proposed_decision IN ('APPROVE', 'REJECT')),
    proposed_amount NUMERIC(12, 2) CHECK (proposed_amount > 0),
    reasons TEXT NOT NULL,                    -- a JSON list of sentences (shown as bullets)
    sources TEXT NOT NULL,
    confidence NUMERIC(3, 2) NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    required_role VARCHAR(15) NOT NULL CHECK (required_role IN ('CLAIMS_OFFICER', 'CLAIMS_MANAGER')),
    status VARCHAR(10) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'ACCEPTED', 'DISMISSED')),
    decided_by INTEGER,
    decided_note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- An approve proposal has an amount, a reject proposal has none.
    CHECK ((proposed_decision = 'APPROVE') = (proposed_amount IS NOT NULL)),
    CHECK ((status = 'PENDING') = (decided_by IS NULL))
);
-- One open proposal per claim: running the agent twice never fills the queue with duplicates.
CREATE UNIQUE INDEX ux_one_pending_proposal ON decision_proposals (claim_id) WHERE status = 'PENDING';

-- What the intake and renewal agents send to customers (document requests, renewal reminders).
CREATE TABLE agent_messages (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id INTEGER NOT NULL REFERENCES agent_runs (id),
    customer_id INTEGER NOT NULL,
    kind VARCHAR(20) NOT NULL CHECK (kind IN ('DOCUMENT_REQUEST', 'RENEWAL_REMINDER')),
    claim_id INTEGER,
    policy_id INTEGER,
    body TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_agent_messages_customer ON agent_messages (customer_id);
