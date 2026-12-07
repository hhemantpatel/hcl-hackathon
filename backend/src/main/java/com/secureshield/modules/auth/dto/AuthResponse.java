package com.secureshield.modules.auth.dto;

import java.util.UUID;

public record AuthResponse(
        String token,
        UUID userId,
        String email,
        String fullName,
        String role,
        boolean kycVerified
) {}
