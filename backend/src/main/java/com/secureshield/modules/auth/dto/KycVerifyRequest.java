package com.secureshield.modules.auth.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record KycVerifyRequest(
        @NotBlank String documentType,
        @NotBlank @Size(min = 4, max = 30) String documentNumber
) {}
