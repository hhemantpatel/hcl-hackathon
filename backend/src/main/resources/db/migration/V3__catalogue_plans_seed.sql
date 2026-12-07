CREATE TABLE IF NOT EXISTS insurance_plans (
    id UUID PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    tier VARCHAR(50) NOT NULL,
    base_premium NUMERIC(12, 2) NOT NULL,
    min_sum_insured NUMERIC(14, 2) NOT NULL,
    max_sum_insured NUMERIC(14, 2) NOT NULL,
    waiting_period_days INT NOT NULL DEFAULT 30,
    co_pay_percent NUMERIC(5, 2) NOT NULL DEFAULT 0.00,
    room_rent_limit VARCHAR(100) NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS plan_wordings (
    id UUID PRIMARY KEY,
    plan_id UUID NOT NULL REFERENCES insurance_plans(id) ON DELETE CASCADE,
    version VARCHAR(30) NOT NULL,
    effective_from DATE NOT NULL,
    content TEXT NOT NULL,
    UNIQUE (plan_id, version)
);

INSERT INTO insurance_plans (id, code, name, tier, base_premium, min_sum_insured, max_sum_insured, waiting_period_days, co_pay_percent, room_rent_limit, active)
VALUES
    ('11111111-1111-1111-1111-111111111101', 'SS-ESSENTIAL', 'SecureShield Essential Care', 'SILVER', 4500.00, 300000.00, 1000000.00, 30, 10.00, 'Single Private Room', TRUE),
    ('11111111-1111-1111-1111-111111111102', 'SS-FAMILY-PLUS', 'SecureShield Family Plus', 'GOLD', 7800.00, 500000.00, 2500000.00, 30, 0.00, 'No Room Rent Cap', TRUE),
    ('11111111-1111-1111-1111-111111111103', 'SS-PLATINUM-ELITE', 'SecureShield Platinum Elite', 'PLATINUM', 12500.00, 1000000.00, 5000000.00, 15, 0.00, 'Suite / No Cap', TRUE)
ON CONFLICT (code) DO NOTHING;

INSERT INTO plan_wordings (id, plan_id, version, effective_from, content)
VALUES
    ('22222222-2222-2222-2222-222222222201', '11111111-1111-1111-1111-111111111101', 'v1.0', '2026-01-01', 'Essential Care covers inpatient hospitalization, 30-day initial waiting period, 10% co-pay, and single private room.'),
    ('22222222-2222-2222-2222-222222222202', '11111111-1111-1111-1111-111111111102', 'v1.0', '2026-01-01', 'Family Plus covers up to 6 family members with zero co-pay, no room rent cap, and maternity rider eligibility after 24 months.'),
    ('22222222-2222-2222-2222-222222222203', '11111111-1111-1111-1111-111111111103', 'v1.0', '2026-01-01', 'Platinum Elite includes 15-day waiting period, zero co-pay, global emergency cover, and annual preventive health checkup.')
ON CONFLICT (plan_id, version) DO NOTHING;
