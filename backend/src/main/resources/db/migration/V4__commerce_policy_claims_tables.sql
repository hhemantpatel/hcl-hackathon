CREATE TABLE IF NOT EXISTS quotes (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id),
    plan_id UUID NOT NULL REFERENCES insurance_plans(id),
    sum_insured NUMERIC(14, 2) NOT NULL,
    calculated_premium NUMERIC(12, 2) NOT NULL,
    primary_applicant_age INT NOT NULL,
    family_members_count INT NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE',
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS proposals (
    id UUID PRIMARY KEY,
    quote_id UUID NOT NULL REFERENCES quotes(id),
    user_id UUID NOT NULL REFERENCES users(id),
    has_pre_existing_condition BOOLEAN NOT NULL DEFAULT FALSE,
    smoker BOOLEAN NOT NULL DEFAULT FALSE,
    health_notes TEXT,
    underwriting_status VARCHAR(30) NOT NULL,
    underwriting_notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS payments (
    id UUID PRIMARY KEY,
    proposal_id UUID NOT NULL REFERENCES proposals(id),
    amount NUMERIC(12, 2) NOT NULL,
    status VARCHAR(30) NOT NULL,
    sandbox_txn_ref VARCHAR(100) NOT NULL UNIQUE,
    paid_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS policies (
    id UUID PRIMARY KEY,
    proposal_id UUID NOT NULL UNIQUE REFERENCES proposals(id),
    user_id UUID NOT NULL REFERENCES users(id),
    plan_id UUID NOT NULL REFERENCES insurance_plans(id),
    policy_number VARCHAR(60) NOT NULL UNIQUE,
    wording_version VARCHAR(30) NOT NULL,
    sum_insured NUMERIC(14, 2) NOT NULL,
    annual_premium NUMERIC(12, 2) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE'
);

CREATE TABLE IF NOT EXISTS claims (
    id UUID PRIMARY KEY,
    policy_id UUID NOT NULL REFERENCES policies(id),
    claimed_amount NUMERIC(12, 2) NOT NULL,
    approved_amount NUMERIC(12, 2),
    status VARCHAR(30) NOT NULL DEFAULT 'SUBMITTED',
    description TEXT NOT NULL,
    submitted_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS claim_documents (
    id UUID PRIMARY KEY,
    claim_id UUID NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    file_name VARCHAR(255) NOT NULL,
    document_type VARCHAR(60) NOT NULL,
    storage_key VARCHAR(255) NOT NULL,
    uploaded_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);
