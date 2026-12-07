-- SecureShield schema (design pack page 5). Run with:  python -m scripts.reset_db
-- Money = NUMERIC(12,2) (exact; PS: never floating point).
-- CHECK / UNIQUE / FK = the last safety net: the DB refuses bad data even if our code has a bug.
-- Each section has an owner; change your own section only and tell the team.

-- reset: drop in reverse order of dependencies (CASCADE also drops the indexes)
DROP TABLE IF EXISTS kb_chunks, kb_documents, ai_logs, audit_log, claim_documents, claims,
  installments, policy_wordings, policy_members, policies, payments, proposal_members, proposals, quotes, addons,
  rating_factors, rating_base, plans, customer_profiles, users CASCADE;

-- ===== Harshita: users and KYC ======================================================
CREATE TABLE users (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    mobile VARCHAR(10) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'CUSTOMER' CHECK (role IN ('CUSTOMER', 'UNDERWRITER', 'CLAIMS_OFFICER', 'CLAIMS_MANAGER', 'ADMIN')),
    -- Staff roles exist only in seed data: /register always creates a CUSTOMER (PS 3.3).
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE customer_profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users (id),
    full_name VARCHAR(200) NOT NULL,
    dob DATE NOT NULL,
    pin_code CHAR(6) NOT NULL CHECK (pin_code ~ '^[0-9]{6}$'),
    pan_encrypted TEXT NOT NULL,          -- never the clear PAN
    pan_masked VARCHAR(10) NOT NULL,      -- ABCDE****F, the only form shown
    kyc_status VARCHAR(10) NOT NULL DEFAULT 'PENDING' CHECK (kyc_status IN ('PENDING', 'VERIFIED')),
    mobile_verified BOOLEAN NOT NULL DEFAULT FALSE,   -- sandbox OTP passed (SS-A5)
    consent_at TIMESTAMPTZ NOT NULL
);

-- ===== Vaibhav: plans, rating tables, add-ons, quotes ================================
CREATE TABLE plans (
    id VARCHAR(10) PRIMARY KEY,           -- e.g. BG-FS
    insurer VARCHAR(100) NOT NULL,
    name VARCHAR(100) NOT NULL,
    room_rent VARCHAR(100) NOT NULL,
    copay_pct INTEGER NOT NULL CHECK (copay_pct BETWEEN 0 AND 100),
    ped_wait_months INTEGER NOT NULL CHECK (ped_wait_months >= 0),
    restoration VARCHAR(100) NOT NULL,
    has_maternity BOOLEAN NOT NULL,
    maternity_cover VARCHAR(100) NOT NULL,
    cashless_hospitals INTEGER NOT NULL,
    claim_settlement_pct INTEGER NOT NULL,
    is_popular BOOLEAN NOT NULL DEFAULT FALSE   -- "Popular" label on the plan card (SS-B5)
);

-- one row per plan and cover amount (PS 3.12 base table)
CREATE TABLE rating_base (
    plan_id VARCHAR(10) NOT NULL REFERENCES plans (id),
    sum_insured INTEGER NOT NULL,
    base_premium NUMERIC(12, 2) NOT NULL CHECK (base_premium > 0),
    PRIMARY KEY (plan_id, sum_insured)
);

-- family factors (key '2A1C' = 2 adults, 1 child) and age-band factors (key '31-35')
CREATE TABLE rating_factors (
    factor_type VARCHAR(10) NOT NULL CHECK (factor_type IN ('FAMILY', 'AGE')),
    key VARCHAR(10) NOT NULL,
    value NUMERIC(5, 2) NOT NULL CHECK (value > 0),
    version VARCHAR(10) NOT NULL DEFAULT '2026.1',
    PRIMARY KEY (factor_type, key)
);

CREATE TABLE addons (
    code VARCHAR(20) PRIMARY KEY,         -- CRITICAL_ILLNESS, PERSONAL_ACCIDENT, OPD
    name VARCHAR(100) NOT NULL,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0)
);

-- a saved quote keeps every part of the breakdown, so the price is fixed for 7 days
CREATE TABLE quotes (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quote_ref VARCHAR(30) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES users (id),
    plan_id VARCHAR(10) NOT NULL REFERENCES plans (id),
    sum_insured INTEGER NOT NULL,
    member_ages INTEGER[] NOT NULL,
    base_premium NUMERIC(12, 2) NOT NULL,
    family_factor NUMERIC(5, 2) NOT NULL,
    age_factor NUMERIC(5, 2) NOT NULL,
    plan_premium NUMERIC(12, 2) NOT NULL,
    discount NUMERIC(12, 2) NOT NULL,
    addon_codes TEXT[] NOT NULL DEFAULT '{}',
    addons_total NUMERIC(12, 2) NOT NULL DEFAULT 0,
    taxes NUMERIC(12, 2) NOT NULL DEFAULT 0,
    total NUMERIC(12, 2) NOT NULL CHECK (total > 0),
    valid_till DATE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_quotes_customer ON quotes (customer_id);

-- ===== Abhishek: proposals, payments, policies ======================================
DROP SEQUENCE IF EXISTS issued_policy_numbers;
CREATE SEQUENCE issued_policy_numbers START WITH 4581;
CREATE TABLE policy_wordings (
    plan_id VARCHAR(10) NOT NULL REFERENCES plans(id),
    effective_date DATE NOT NULL,
    version VARCHAR(10) NOT NULL,
    PRIMARY KEY (plan_id, effective_date)
);
CREATE TABLE proposals (
    declaration_accepted BOOLEAN NOT NULL DEFAULT FALSE,
    wording_read BOOLEAN NOT NULL DEFAULT FALSE,
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quote_id INTEGER NOT NULL REFERENCES quotes (id),
    status VARCHAR(10) NOT NULL CHECK (status IN ('ACCEPTED', 'REFERRED', 'DECLINED')),
    uw_reason TEXT NOT NULL,
    nominee_name VARCHAR(200) NOT NULL,
    nominee_relationship VARCHAR(50) NOT NULL,
    nominee_share INTEGER NOT NULL CHECK (nominee_share BETWEEN 1 AND 100),
    address TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    reviewed_by INTEGER REFERENCES users (id),   -- the underwriter who decided a REFERRED proposal
    review_note TEXT
);
CREATE INDEX ix_proposals_quote ON proposals (quote_id);

CREATE TABLE proposal_members (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    proposal_id INTEGER NOT NULL REFERENCES proposals (id),
    name VARCHAR(200) NOT NULL,
    dob DATE NOT NULL,
    relationship VARCHAR(20) NOT NULL,
    condition TEXT,                       -- NULL = no existing condition declared
    condition_since DATE
);

-- idempotency_key UNIQUE: a double click can never create two payments
-- A payment pays EITHER a proposal (buying = policy year 1) OR a renewal of a policy (year 2, 3 ...).
CREATE TABLE payments (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    proposal_id INTEGER REFERENCES proposals (id),          -- set when buying
    policy_id INTEGER,                                      -- set when renewing (FK added below)
    policy_year INTEGER NOT NULL DEFAULT 1 CHECK (policy_year >= 1),
    idempotency_key VARCHAR(64) NOT NULL UNIQUE,
    method VARCHAR(12) NOT NULL CHECK (method IN ('UPI', 'CARD', 'NETBANKING')),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    status VARCHAR(10) NOT NULL CHECK (status IN ('SUCCESS', 'FAILED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- exactly one purpose: buying (proposal, year 1) or renewing (policy, year 2+)
    CHECK ((proposal_id IS NOT NULL AND policy_id IS NULL AND policy_year = 1)
        OR (proposal_id IS NULL AND policy_id IS NOT NULL AND policy_year >= 2))
);
-- At most ONE successful payment per proposal (buying) ...
CREATE UNIQUE INDEX ux_successful_payment ON payments(proposal_id) WHERE status='SUCCESS';
-- ... and at most ONE successful payment per policy year (renewing). Failed tries never count.
CREATE UNIQUE INDEX ux_successful_renewal ON payments(policy_id, policy_year) WHERE status='SUCCESS';
CREATE INDEX ix_payments_proposal ON payments (proposal_id);

-- proposal_id UNIQUE: one proposal can never make two policies.
-- It is NULL only for the two seeded old policies (Neha, Priya); UNIQUE allows many NULLs.
-- wording_version: the wording in force on start_date; it never changes later.
CREATE TABLE policies (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    policy_no VARCHAR(30) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES users (id),
    plan_id VARCHAR(10) NOT NULL REFERENCES plans (id),
    proposal_id INTEGER UNIQUE REFERENCES proposals (id),
    sum_insured INTEGER NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL CHECK (end_date > start_date),
    free_look_end DATE NOT NULL,
    premium_paid NUMERIC(12, 2) NOT NULL,
    status VARCHAR(10) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'CANCELLED')),
    wording_version VARCHAR(10) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_policies_customer ON policies (customer_id);

-- payments is created before policies, so its renewal link to policies is added here.
ALTER TABLE payments ADD FOREIGN KEY (policy_id) REFERENCES policies (id);

CREATE TABLE policy_members (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    policy_id INTEGER NOT NULL REFERENCES policies (id),
    name VARCHAR(200) NOT NULL,
    dob DATE NOT NULL,
    relationship VARCHAR(20) NOT NULL
);

-- installments: one row per PAID policy year (the premium is paid yearly, PS 3.12).
-- A row is added only when that year's premium is paid, so a new policy has exactly 1 row:
--   issue a policy  -> INSERT year 1 (same transaction as the policy INSERT)
--   pay a renewal   -> INSERT the next year, and move policies.end_date to its year_end
-- Renewal due date = policies.end_date + 1 day; the 30-day grace period counts from there.
-- policies.start_date never moves at renewal: waiting periods and the wording version count from it.
CREATE TABLE installments (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    policy_id INTEGER NOT NULL REFERENCES policies (id),
    policy_year INTEGER NOT NULL CHECK (policy_year >= 1),  -- 1, 2, 3 ...
    year_start DATE NOT NULL,                            -- cover for this year: year_start .. year_end
    year_end DATE NOT NULL CHECK (year_end > year_start),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    paid_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    payment_id INTEGER UNIQUE REFERENCES payments (id),  -- NULL only for years paid before our system
    UNIQUE (policy_id, policy_year)                      -- a year can never be paid twice
);

-- ===== Harshita: claims =============================================================
-- Claim numbers CL-26-0390, 0391 ... The seed already has CL-26-0388 and 0389 (PS 3.12),
-- so new claims start at 390. A sequence never gives the same number twice, even in a race.
DROP SEQUENCE IF EXISTS claim_numbers;
CREATE SEQUENCE claim_numbers START WITH 390;
CREATE TABLE claims (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    claim_no VARCHAR(20) NOT NULL UNIQUE,
    policy_id INTEGER NOT NULL REFERENCES policies (id),
    member_id INTEGER NOT NULL REFERENCES policy_members (id),
    hospital VARCHAR(200) NOT NULL,
    admission_date DATE NOT NULL,
    mode VARCHAR(15) NOT NULL CHECK (mode IN ('CASHLESS', 'REIMBURSEMENT')),
    estimate NUMERIC(12, 2) NOT NULL CHECK (estimate > 0),
    status VARCHAR(20) NOT NULL DEFAULT 'INTIMATED'
        CHECK (status IN ('INTIMATED', 'DOCUMENTS_COMPLETE', 'ELIGIBILITY_CHECK', 'DECIDED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Filled by a claims officer or senior claims manager (SS-G5); NULL until decided.
    decision VARCHAR(10) CHECK (decision IN ('APPROVED', 'REJECTED')),
    approved_amount NUMERIC(12, 2) CHECK (approved_amount > 0),
    decision_note TEXT,
    decided_by INTEGER REFERENCES users (id),
    decided_on DATE,                   -- the demo clock (DEMO_TODAY), like every other date
    -- A decided claim must say what was decided (the DB backs up the route's rule).
    CHECK ((status = 'DECIDED') = (decision IS NOT NULL))
);
CREATE INDEX ix_claims_policy ON claims (policy_id);

CREATE TABLE claim_documents (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    claim_id INTEGER NOT NULL REFERENCES claims (id),
    doc_type VARCHAR(20) NOT NULL
        CHECK (doc_type IN ('ID_CARD', 'DOCTOR_ADVICE', 'COST_ESTIMATE', 'DISCHARGE_SUMMARY')),
    status VARCHAR(10) NOT NULL DEFAULT 'DUE' CHECK (status IN ('DUE', 'RECEIVED')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (claim_id, doc_type)
);

-- ===== Shared: audit of important actions (proposal, payment, policy issue, claim) ====
CREATE TABLE audit_log (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id INTEGER,
    action VARCHAR(50) NOT NULL,
    entity VARCHAR(30) NOT NULL,
    entity_id INTEGER,
    detail TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ===== Hemant: one row per AI call (PS 1.4: module, masked input, sources, output, latency)
CREATE TABLE ai_logs (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id INTEGER,                      -- NULL for a visitor
    module VARCHAR(10) NOT NULL CHECK (module IN ('ADVISOR', 'KNOWLEDGE')),
    masked_input TEXT NOT NULL,
    sources TEXT NOT NULL DEFAULT '',
    output TEXT NOT NULL DEFAULT '',
    confidence VARCHAR(10),
    status VARCHAR(20) NOT NULL,          -- ANSWERED / NOT_FOUND / CLARIFY / FALLBACK
    latency_ms INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- The knowledge-base tables (need pgvector) are in database/vector.sql.
