package com.secureshield.modules.proposal.dto;

import jakarta.validation.constraints.NotNull;
import java.util.UUID;

public record ProposalRequest(
        @NotNull UUID quoteId,
        boolean hasPreExistingCondition,
        boolean smoker,
        String healthNotes
) {}
