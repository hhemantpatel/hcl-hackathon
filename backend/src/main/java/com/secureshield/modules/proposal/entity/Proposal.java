package com.secureshield.modules.proposal.entity;

import jakarta.persistence.*;
import java.time.OffsetDateTime;
import java.util.UUID;

@Entity
@Table(name = "proposals")
public class Proposal {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "quote_id", nullable = false)
    private UUID quoteId;

    @Column(name = "user_id", nullable = false)
    private UUID userId;

    @Column(name = "has_pre_existing_condition", nullable = false)
    private boolean hasPreExistingCondition;

    @Column(nullable = false)
    private boolean smoker;

    @Column(name = "health_notes", columnDefinition = "TEXT")
    private String healthNotes;

    @Column(name = "underwriting_status", nullable = false)
    private String underwritingStatus;

    @Column(name = "underwriting_notes", columnDefinition = "TEXT")
    private String underwritingNotes;

    @Column(name = "created_at", nullable = false, updatable = false)
    private OffsetDateTime createdAt = OffsetDateTime.now();

    public UUID getId() { return id; }
    public UUID getQuoteId() { return quoteId; }
    public void setQuoteId(UUID quoteId) { this.quoteId = quoteId; }
    public UUID getUserId() { return userId; }
    public void setUserId(UUID userId) { this.userId = userId; }
    public boolean isHasPreExistingCondition() { return hasPreExistingCondition; }
    public void setHasPreExistingCondition(boolean hasPreExistingCondition) { this.hasPreExistingCondition = hasPreExistingCondition; }
    public boolean isSmoker() { return smoker; }
    public void setSmoker(boolean smoker) { this.smoker = smoker; }
    public String getHealthNotes() { return healthNotes; }
    public void setHealthNotes(String healthNotes) { this.healthNotes = healthNotes; }
    public String getUnderwritingStatus() { return underwritingStatus; }
    public void setUnderwritingStatus(String underwritingStatus) { this.underwritingStatus = underwritingStatus; }
    public String getUnderwritingNotes() { return underwritingNotes; }
    public void setUnderwritingNotes(String underwritingNotes) { this.underwritingNotes = underwritingNotes; }
    public OffsetDateTime getCreatedAt() { return createdAt; }
}
