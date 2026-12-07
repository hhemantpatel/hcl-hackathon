package com.secureshield.modules.payment.dto;

import jakarta.validation.constraints.NotNull;
import java.util.UUID;

public record SandboxPaymentRequest(
        @NotNull UUID proposalId,
        boolean simulateFailure
) {}
