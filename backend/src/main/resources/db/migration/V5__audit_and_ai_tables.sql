CREATE TABLE IF NOT EXISTS ai_audit_logs (
    id UUID PRIMARY KEY,
    user_id UUID,
    module VARCHAR(30) NOT NULL,
    prompt_summary TEXT NOT NULL,
    response_summary TEXT NOT NULL,
    guardrail_triggered BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ai_audit_logs_created_at ON ai_audit_logs(created_at DESC);
