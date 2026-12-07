package com.secureshield.modules.auth.dto;

import java.time.OffsetDateTime;
import java.util.UUID;

public record KycResponse(
        UUID kycId,
        UUID userId,
        String documentType,
        String documentNumberMasked,
        String status,
        OffsetDateTime verifiedAt
) {}
