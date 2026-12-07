# Demo script (5 minutes, follows PS 3.11)

Before (and always AFTER running pytest, so the live claim gets CL-26-0390): `python -m scripts.reset_db`, start the API (port 8001) and the frontend (port 5173),
`ollama serve` running. Accounts: neha.kulkarni@example.com / priya.nair@example.com /
admin@secureshield.example, password `Demo@1234`. Keep a backup screen recording ready.

| Time | Who | Scenario | What to show and say |
|---|---|---|---|
| 0:00-0:30 | Hemant | intro | Problem, users, stack (React, FastAPI, PostgreSQL + pgvector, local models). "Rules in code, the model only reads and writes text." |
| 0:30-1:15 | Harshita | 1, 2, 3 | Register: PAN shown as `ABCDE****F`, KYC status. Invalid PAN (9 chars), weak password, age under 18: inline errors. Open another customer's policy URL: refused. |
| 1:15-2:00 | Vaibhav | 4, 5, 6, 7 | Quick quote for Neha (35), Aditya (33), Aarav (6), INR 10 lakh: 14,883 / 19,239 / 21,417 / 27,951. Family Shield at 20 lakh: 29,948. Compare three plans. Breakdown with critical illness + personal accident: total 23,296. |
| 2:00-3:00 | Abhishek | 8, 9, 10, 11 | Proposal with Aditya's hypertension: Accepted. Heart disease: Referred; a 70-year-old: Declined (no payment possible). Pay with `@okbank` and click twice: one payment, policy POL-HF-26-004581, free-look until 25 Dec 2026. A `@fail` payment: no policy, retry works. |
| 3:00-3:30 | Harshita | 12 | Raise a cashless claim on Neha's Care Plus, estimate INR 1,25,000: it is accepted and gets the next number. Then open the seeded **CL-26-0388** (same claim, intimated 24 Nov, documents complete 25 Nov; seeded because those PS dates are before the demo day): tracker steps with dates, now in the eligibility check, discharge summary shown as due. |
| 3:30-4:30 | Hemant | 13, 14, 15 | Advisor: family of three, 10 lakh, short waiting period first, under 25,000, no maternity: Family Shield 21,417 first, Care Plus 19,239 second, Premier Health 27,951 labelled Above budget, Care Basic left out with its reason. "Will it definitely pay?": no promise. "I need health insurance.": clarifying question. |
| 4:30-5:00 | Hemant | 16-20 | Ask SecureShield as Neha (Family Shield): 24 months + 30-day initial wait, HIGH, wording 2026.1. As Priya: 36 months, wording 2025.2. "Singapore?": not found + follow-up. "Who approves above 1,00,000?": no staff document. Stop Ollama: friendly fallback, the journey still works. |

Close (Hemant, 10 s): "Every number on screen came from code or from an approved document,
with its source. The model never decides a premium, a claim or what a customer may see."
