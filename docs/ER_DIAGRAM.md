# SecureShield — Database ER Diagram

```mermaid
erDiagram
    USERS ||--o{ KYC_RECORDS : submits
    USERS ||--o{ QUOTES : requests
    USERS ||--o{ PROPOSALS : submits
    USERS ||--o{ POLICIES : holds
    USERS ||--o{ AI_AUDIT_LOGS : triggers

    INSURANCE_PLANS ||--o{ PLAN_WORDINGS : has_versions
    INSURANCE_PLANS ||--o{ QUOTES : quoted_in
    QUOTES ||--o| PROPOSALS : converts_to
    PROPOSALS ||--o{ PAYMENTS : paid_via
    PROPOSALS ||--o| POLICIES : issues
    POLICIES ||--o{ CLAIMS : has
    CLAIMS ||--o{ CLAIM_DOCUMENTS : includes

    PLAN_WORDINGS ||--o{ VECTOR_EMBEDDINGS : indexed_as

    USERS {
        uuid id PK
        string email UK
        string password_hash
        string full_name
        string role
        boolean kyc_verified
        timestamp created_at
    }
    KYC_RECORDS {
        uuid id PK
        uuid user_id FK
        string document_type
        string document_number_masked
        string status
        timestamp verified_at
    }
    INSURANCE_PLANS {
        uuid id PK
        string code UK
        string name
        string tier
        decimal base_premium
        decimal min_sum_insured
        decimal max_sum_insured
        boolean active
    }
    PLAN_WORDINGS {
        uuid id PK
        uuid plan_id FK
        string version
        date effective_from
        text content
    }
    QUOTES {
        uuid id PK
        uuid user_id FK
        uuid plan_id FK
        decimal sum_insured
        decimal calculated_premium
        jsonb applicant_profile
        string status
        timestamp expires_at
    }
    PROPOSALS {
        uuid id PK
        uuid quote_id FK
        uuid user_id FK
        jsonb health_declaration
        string underwriting_status
        text underwriting_notes
    }
    PAYMENTS {
        uuid id PK
        uuid proposal_id FK
        decimal amount
        string status
        string sandbox_txn_ref
        timestamp paid_at
    }
    POLICIES {
        uuid id PK
        uuid proposal_id FK
        uuid user_id FK
        string policy_number UK
        string wording_version
        date start_date
        date end_date
        string status
    }
    CLAIMS {
        uuid id PK
        uuid policy_id FK
        decimal claimed_amount
        decimal approved_amount
        string status
        text description
        timestamp submitted_at
    }
    CLAIM_DOCUMENTS {
        uuid id PK
        uuid claim_id FK
        string file_name
        string document_type
        string storage_key
    }
    VECTOR_EMBEDDINGS {
        uuid id PK
        uuid wording_id FK
        string version
        text chunk_text
        vector embedding
    }
    AI_AUDIT_LOGS {
        uuid id PK
        uuid user_id FK
        string module
        text prompt_summary
        text response_summary
        boolean guardrail_triggered
        timestamp created_at
    }
```
