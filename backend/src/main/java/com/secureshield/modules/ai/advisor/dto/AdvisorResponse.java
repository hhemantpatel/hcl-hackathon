package com.secureshield.modules.ai.advisor.dto;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;

public record AdvisorResponse(
        String extractedNeeds,
        String clarifyingQuestion,
        List<PlanRecommendation> recommendations
) {
    public record PlanRecommendation(
            UUID planId,
            String planCode,
            String planName,
            String tier,
            BigDecimal sumInsured,
            BigDecimal totalAnnualPremium,
            String reason
    ) {}
}
