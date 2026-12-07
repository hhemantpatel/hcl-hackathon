package com.secureshield.modules.claims.dto;

import jakarta.validation.constraints.NotBlank;

public record ClaimDocumentRequest(
        @NotBlank String fileName,
        @NotBlank String documentType
) {}
