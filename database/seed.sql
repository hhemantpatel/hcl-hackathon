-- Synthetic demo data from PS section 3.12 (all invented; not real insurance data).
-- Users, policies and claims are seeded by their owners (they need hashed passwords
-- and an encrypted PAN, so they are added from Python in scripts/reset_db.py).

-- ===== Vaibhav: plan catalogue (PS 3.12 "Sample plan catalogue") =====================
-- is_popular: the "Popular" label (SS-B5). Which plan carries it is a demo-data choice.
INSERT INTO plans (id, insurer, name, room_rent, copay_pct, ped_wait_months, restoration,
                   has_maternity, maternity_cover, cashless_hospitals, claim_settlement_pct,
                   is_popular) VALUES
('OR-CB', 'Orion Insurance',   'Care Basic',     'Up to INR 5,000 a day', 10, 36, 'None',
  FALSE, 'Not covered', 6200, 94, FALSE),
('OR-CP', 'Orion Insurance',   'Care Plus',      'Single private room',    0, 36, 'Once a year',
  FALSE, 'Not covered', 6200, 94, FALSE),
('BG-FS', 'Bluecrest General', 'Family Shield',  'Any room',               0, 24, 'Once a year',
  FALSE, 'Not covered', 9800, 96, TRUE),
('HL-PH', 'Harbor Life',       'Premier Health', 'Any room',               0, 12, 'Unlimited',
  TRUE, 'After 2 years, up to INR 50,000', 11500, 97, FALSE);

-- base premium for each plan and cover amount (Premier Health is not offered at 5 lakh)
INSERT INTO rating_base (plan_id, sum_insured, base_premium) VALUES
('OR-CB',  500000,  5600), ('OR-CB', 1000000,  8200), ('OR-CB', 2000000, 11400),
('OR-CP',  500000,  7400), ('OR-CP', 1000000, 10600), ('OR-CP', 2000000, 14800),
('BG-FS',  500000,  8300), ('BG-FS', 1000000, 11800), ('BG-FS', 2000000, 16500),
                           ('HL-PH', 1000000, 15400), ('HL-PH', 2000000, 21600);

-- family-type factors: key = adults "A" children "C"
INSERT INTO rating_factors (factor_type, key, value) VALUES
('FAMILY', '1A0C', 1.00), ('FAMILY', '2A0C', 1.55),
('FAMILY', '2A1C', 1.65), ('FAMILY', '2A2C', 1.75);

-- age-band factors of the eldest member
INSERT INTO rating_factors (factor_type, key, value) VALUES
('AGE', '0-30', 1.00), ('AGE', '31-35', 1.10), ('AGE', '36-40', 1.25),
('AGE', '41-45', 1.45), ('AGE', '46-50', 1.75);

INSERT INTO addons (code, name, price) VALUES
('CRITICAL_ILLNESS', 'Critical illness cover', 2300),
('PERSONAL_ACCIDENT', 'Personal accident cover', 650),
('OPD', 'Outpatient (OPD) cover', 1400);

-- Effective wording catalogue for policy issuance (independent of the optional vector index).
INSERT INTO policy_wordings(plan_id,effective_date,version) VALUES
('OR-CP','2025-01-01','2025.1'), ('BG-FS','2025-01-01','2025.2'),
('BG-FS','2026-04-01','2026.1'), ('OR-CB','2026-01-01','demo.1'),
('HL-PH','2026-01-01','demo.1');
