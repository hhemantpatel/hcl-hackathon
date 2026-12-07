package com.secureshield.modules.quote.entity;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.OffsetDateTime;
import java.util.UUID;

@Entity
@Table(name = "quotes")
public class Quote {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "user_id", nullable = false)
    private UUID userId;

    @Column(name = "plan_id", nullable = false)
    private UUID planId;

    @Column(name = "sum_insured", nullable = false, precision = 14, scale = 2)
    private BigDecimal sumInsured;

    @Column(name = "calculated_premium", nullable = false, precision = 12, scale = 2)
    private BigDecimal calculatedPremium;

    @Column(name = "primary_applicant_age", nullable = false)
    private int primaryApplicantAge;

    @Column(name = "family_members_count", nullable = false)
    private int familyMembersCount;

    @Column(nullable = false)
    private String status = "ACTIVE";

    @Column(name = "expires_at", nullable = false)
    private OffsetDateTime expiresAt;

    @Column(name = "created_at", nullable = false, updatable = false)
    private OffsetDateTime createdAt = OffsetDateTime.now();

    public UUID getId() { return id; }
    public UUID getUserId() { return userId; }
    public void setUserId(UUID userId) { this.userId = userId; }
    public UUID getPlanId() { return planId; }
    public void setPlanId(UUID planId) { this.planId = planId; }
    public BigDecimal getSumInsured() { return sumInsured; }
    public void setSumInsured(BigDecimal sumInsured) { this.sumInsured = sumInsured; }
    public BigDecimal getCalculatedPremium() { return calculatedPremium; }
    public void setCalculatedPremium(BigDecimal calculatedPremium) { this.calculatedPremium = calculatedPremium; }
    public int getPrimaryApplicantAge() { return primaryApplicantAge; }
    public void setPrimaryApplicantAge(int primaryApplicantAge) { this.primaryApplicantAge = primaryApplicantAge; }
    public int getFamilyMembersCount() { return familyMembersCount; }
    public void setFamilyMembersCount(int familyMembersCount) { this.familyMembersCount = familyMembersCount; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public OffsetDateTime getExpiresAt() { return expiresAt; }
    public void setExpiresAt(OffsetDateTime expiresAt) { this.expiresAt = expiresAt; }
    public OffsetDateTime getCreatedAt() { return createdAt; }
}
