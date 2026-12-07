package com.secureshield.modules.ai.rag.dto;

import jakarta.validation.constraints.NotBlank;

public record RagRequest(
        @NotBlank String question,
        String wordingVersion
) {}
