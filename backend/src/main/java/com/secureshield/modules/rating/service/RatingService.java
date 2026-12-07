package com.secureshield.modules.rating.service;

import com.secureshield.modules.catalogue.entity.InsurancePlan;
import com.secureshield.modules.catalogue.repository.InsurancePlanRepository;
import com.secureshield.modules.rating.dto.RatingBreakdown;
import com.secureshield.modules.rating.dto.RatingRequest;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.math.BigDecimal;
import java.math.RoundingMode;

@Service
public class RatingService {

    private static final BigDecimal BASE_SUM_INSURED_UNIT = new BigDecimal("500000.00");
    private static final BigDecimal GST_RATE = new BigDecimal("0.18");
    private static final BigDecimal MATERNITY_RIDER_FEE = new BigDecimal("1800.00");
    private static final BigDecimal CRITICAL_ILLNESS_RIDER_FEE = new BigDecimal("2200.00");

    private final InsurancePlanRepository planRepository;

    public RatingService(InsurancePlanRepository planRepository) {
        this.planRepository = planRepository;
    }

    public RatingBreakdown calculatePremium(RatingRequest request) {
        InsurancePlan plan = planRepository.findById(request.planId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Plan not found"));

        if (request.sumInsured().compareTo(plan.getMinSumInsured()) < 0
                || request.sumInsured().compareTo(plan.getMaxSumInsured()) > 0) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Sum insured must be between " + plan.getMinSumInsured() + " and " + plan.getMaxSumInsured()
            );
        }

        BigDecimal sumInsuredFactor = request.sumInsured()
                .divide(BASE_SUM_INSURED_UNIT, 4, RoundingMode.HALF_UP);
        BigDecimal scaledBase = plan.getBasePremium()
                .multiply(sumInsuredFactor)
                .setScale(2, RoundingMode.HALF_UP);

        BigDecimal ageLoadingRate = resolveAgeLoadingRate(request.primaryApplicantAge());
        BigDecimal ageLoading = scaledBase.multiply(ageLoadingRate).setScale(2, RoundingMode.HALF_UP);

        int extraMembers = Math.max(0, request.familyMembersCount() - 1);
        BigDecimal familyLoading = scaledBase
                .multiply(new BigDecimal("0.20"))
                .multiply(BigDecimal.valueOf(extraMembers))
                .setScale(2, RoundingMode.HALF_UP);

        BigDecimal riderTotal = BigDecimal.ZERO.setScale(2, RoundingMode.HALF_UP);
        if (request.includeMaternityRider()) {
            riderTotal = riderTotal.add(MATERNITY_RIDER_FEE);
        }
        if (request.includeCriticalIllnessRider()) {
            riderTotal = riderTotal.add(CRITICAL_ILLNESS_RIDER_FEE);
        }

        BigDecimal subtotal = scaledBase.add(ageLoading).add(familyLoading).add(riderTotal)
                .setScale(2, RoundingMode.HALF_UP);
        BigDecimal gstAmount = subtotal.multiply(GST_RATE).setScale(2, RoundingMode.HALF_UP);
        BigDecimal totalAnnualPremium = subtotal.add(gstAmount).setScale(2, RoundingMode.HALF_UP);

        return new RatingBreakdown(
                plan.getId(),
                plan.getName(),
                request.sumInsured().setScale(2, RoundingMode.HALF_UP),
                scaledBase,
                ageLoading,
                familyLoading,
                riderTotal,
                subtotal,
                gstAmount,
                totalAnnualPremium,
                "INR"
        );
    }

    private BigDecimal resolveAgeLoadingRate(int age) {
        if (age <= 30) return BigDecimal.ZERO;
        if (age <= 45) return new BigDecimal("0.15");
        if (age <= 60) return new BigDecimal("0.35");
        return new BigDecimal("0.60");
    }
}
