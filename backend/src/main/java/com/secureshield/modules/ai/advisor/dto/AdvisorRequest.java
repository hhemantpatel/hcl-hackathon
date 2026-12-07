package com.secureshield.modules.ai.advisor.dto;

import jakarta.validation.constraints.NotBlank;
import java.math.BigDecimal;

public record AdvisorRequest(
        @NotBlank String query,
        Integer applicantAge,
        Integer familyMembersCount,
        BigDecimal desiredSumInsured
) {}
