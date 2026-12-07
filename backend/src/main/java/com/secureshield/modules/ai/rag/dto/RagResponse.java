package com.secureshield.modules.ai.rag.dto;

import java.util.List;

public record RagResponse(
        String answer,
        String wordingVersion,
        boolean grounded,
        List<Citation> citations
) {
    public record Citation(
            String version,
            String excerpt
    ) {}
}
