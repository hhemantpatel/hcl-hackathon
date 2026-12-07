package com.secureshield.modules.catalogue.dto;

import java.math.BigDecimal;
import java.util.UUID;

public record PlanResponse(
        UUID id,
        String code,
        String name,
        String tier,
        BigDecimal basePremium,
        BigDecimal minSumInsured,
        BigDecimal maxSumInsured,
        int waitingPeriodDays,
        BigDecimal coPayPercent,
        String roomRentLimit,
        String latestWordingVersion
) {}
