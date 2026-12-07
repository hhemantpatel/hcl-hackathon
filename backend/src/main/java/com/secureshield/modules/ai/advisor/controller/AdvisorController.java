package com.secureshield.modules.ai.advisor.controller;

import com.secureshield.modules.ai.advisor.dto.AdvisorRequest;
import com.secureshield.modules.ai.advisor.dto.AdvisorResponse;
import com.secureshield.modules.ai.advisor.service.AdvisorService;
import jakarta.validation.Valid;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.UUID;

@RestController
@RequestMapping("/api/v1/ai/advisor")
public class AdvisorController {

    private final AdvisorService advisorService;

    public AdvisorController(AdvisorService advisorService) {
        this.advisorService = advisorService;
    }

    @PostMapping("/recommend")
    public AdvisorResponse recommend(Authentication authentication, @Valid @RequestBody AdvisorRequest request) {
        UUID userId = authentication != null ? UUID.fromString(authentication.getName()) : null;
        return advisorService.recommend(userId, request);
    }
}
