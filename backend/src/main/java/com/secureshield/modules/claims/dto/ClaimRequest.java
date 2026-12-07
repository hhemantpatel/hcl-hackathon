package com.secureshield.modules.claims.dto;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.math.BigDecimal;
import java.util.UUID;

public record ClaimRequest(
        @NotNull UUID policyId,
        @NotNull @DecimalMin("1.00") BigDecimal claimedAmount,
        @NotBlank String description
) {}
