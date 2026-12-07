package com.secureshield.modules.ai.advisor.service;

import com.secureshield.modules.ai.advisor.dto.AdvisorRequest;
import com.secureshield.modules.ai.advisor.dto.AdvisorResponse;
import com.secureshield.modules.audit.service.AuditService;
import com.secureshield.modules.catalogue.entity.InsurancePlan;
import com.secureshield.modules.catalogue.repository.InsurancePlanRepository;
import com.secureshield.modules.rating.dto.RatingBreakdown;
import com.secureshield.modules.rating.dto.RatingRequest;
import com.secureshield.modules.rating.service.RatingService;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;

@Service
public class AdvisorService {

    private final InsurancePlanRepository planRepository;
    private final RatingService ratingService;
    private final AuditService auditService;

    public AdvisorService(
            InsurancePlanRepository planRepository,
            RatingService ratingService,
            AuditService auditService) {
        this.planRepository = planRepository;
        this.ratingService = ratingService;
        this.auditService = auditService;
    }

    public AdvisorResponse recommend(UUID userId, AdvisorRequest request) {
        String lower = request.query().toLowerCase();
        int age = request.applicantAge() != null ? request.applicantAge() : 32;
        int familyCount = request.familyMembersCount() != null
                ? request.familyMembersCount()
                : (lower.contains("family") || lower.contains("kids") ? 3 : 1);
        BigDecimal desiredSum = request.desiredSumInsured() != null
                ? request.desiredSumInsured()
                : new BigDecimal("500000.00");

        boolean needsMaternity = lower.contains("maternity") || lower.contains("baby");
        boolean needsZeroCopay = lower.contains("zero co-pay") || lower.contains("no co-pay");

        List<InsurancePlan> activePlans = planRepository.findByActiveTrueOrderByBasePremiumAsc();
        List<AdvisorResponse.PlanRecommendation> recommendations = activePlans.stream()
                .map(plan -> {
                    BigDecimal boundedSum = desiredSum
                            .max(plan.getMinSumInsured())
                            .min(plan.getMaxSumInsured());

                    RatingBreakdown breakdown = ratingService.calculatePremium(new RatingRequest(
                            plan.getId(),
                            boundedSum,
                            age,
                            familyCount,
                            needsMaternity,
                            false
                    ));

                    String reason = buildReason(plan, needsMaternity, needsZeroCopay);
                    return new AdvisorResponse.PlanRecommendation(
                            plan.getId(),
                            plan.getCode(),
                            plan.getName(),
                            plan.getTier(),
                            breakdown.sumInsured(),
                            breakdown.totalAnnualPremium(),
                            reason
                    );
                })
                .toList();

        String clarifyingQuestion = request.applicantAge() == null
                ? "Could you confirm the primary applicant's age for an exact quote?"
                : null;

        String extractedNeeds = String.format(
                "age=%d, familyMembers=%d, desiredSumInsured=%s, maternity=%s",
                age, familyCount, desiredSum, needsMaternity
        );

        auditService.logAiInteraction(
                userId,
                "AI-A_ADVISOR",
                request.query(),
                "Returned " + recommendations.size() + " rating-engine-backed recommendations",
                false
        );

        return new AdvisorResponse(extractedNeeds, clarifyingQuestion, recommendations);
    }

    private String buildReason(InsurancePlan plan, boolean needsMaternity, boolean needsZeroCopay) {
        if (needsZeroCopay && plan.getCoPayPercent().compareTo(BigDecimal.ZERO) == 0) {
            return "Matches zero co-pay preference with " + plan.getRoomRentLimit() + ".";
        }
        if (needsMaternity && "GOLD".equals(plan.getTier())) {
            return "Supports family floater with maternity rider eligibility.";
        }
        return plan.getTier() + " tier plan with " + plan.getWaitingPeriodDays() + "-day waiting period.";
    }
}
