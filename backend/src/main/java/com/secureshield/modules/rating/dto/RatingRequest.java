package com.secureshield.modules.rating.dto;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

import java.math.BigDecimal;
import java.util.UUID;

public record RatingRequest(
        @NotNull UUID planId,
        @NotNull @DecimalMin("100000.00") BigDecimal sumInsured,
        @Min(18) @Max(85) int primaryApplicantAge,
        @Min(1) @Max(8) int familyMembersCount,
        boolean includeMaternityRider,
        boolean includeCriticalIllnessRider
) {}
