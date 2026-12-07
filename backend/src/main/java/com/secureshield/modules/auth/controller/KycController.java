package com.secureshield.modules.auth.controller;

import com.secureshield.modules.auth.dto.KycResponse;
import com.secureshield.modules.auth.dto.KycVerifyRequest;
import com.secureshield.modules.auth.service.KycService;
import jakarta.validation.Valid;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.UUID;

@RestController
@RequestMapping("/api/v1/kyc")
public class KycController {

    private final KycService kycService;

    public KycController(KycService kycService) {
        this.kycService = kycService;
    }

    @PostMapping("/verify")
    public KycResponse verify(Authentication authentication, @Valid @RequestBody KycVerifyRequest request) {
        UUID userId = UUID.fromString(authentication.getName());
        return kycService.verifyKyc(userId, request);
    }
}
