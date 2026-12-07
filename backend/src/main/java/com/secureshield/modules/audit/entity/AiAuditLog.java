package com.secureshield.modules.audit.entity;

import jakarta.persistence.*;
import java.time.OffsetDateTime;
import java.util.UUID;

@Entity
@Table(name = "ai_audit_logs")
public class AiAuditLog {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "user_id")
    private UUID userId;

    @Column(nullable = false)
    private String module;

    @Column(name = "prompt_summary", nullable = false, columnDefinition = "TEXT")
    private String promptSummary;

    @Column(name = "response_summary", nullable = false, columnDefinition = "TEXT")
    private String responseSummary;

    @Column(name = "guardrail_triggered", nullable = false)
    private boolean guardrailTriggered;

    @Column(name = "created_at", nullable = false, updatable = false)
    private OffsetDateTime createdAt = OffsetDateTime.now();

    public UUID getId() { return id; }
    public UUID getUserId() { return userId; }
    public void setUserId(UUID userId) { this.userId = userId; }
    public String getModule() { return module; }
    public void setModule(String module) { this.module = module; }
    public String getPromptSummary() { return promptSummary; }
    public void setPromptSummary(String promptSummary) { this.promptSummary = promptSummary; }
    public String getResponseSummary() { return responseSummary; }
    public void setResponseSummary(String responseSummary) { this.responseSummary = responseSummary; }
    public boolean isGuardrailTriggered() { return guardrailTriggered; }
    public void setGuardrailTriggered(boolean guardrailTriggered) { this.guardrailTriggered = guardrailTriggered; }
    public OffsetDateTime getCreatedAt() { return createdAt; }
}
