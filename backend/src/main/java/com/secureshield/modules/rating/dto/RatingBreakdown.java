package com.secureshield.modules.rating.dto;

import java.math.BigDecimal;
import java.util.UUID;

public record RatingBreakdown(
        UUID planId,
        String planName,
        BigDecimal sumInsured,
        BigDecimal basePremium,
        BigDecimal ageLoading,
        BigDecimal familyLoading,
        BigDecimal riderTotal,
        BigDecimal subtotal,
        BigDecimal gstAmount,
        BigDecimal totalAnnualPremium,
        String currency
) {}
