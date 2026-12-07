package com.secureshield.modules.ai.rag.controller;

import com.secureshield.modules.ai.rag.dto.RagRequest;
import com.secureshield.modules.ai.rag.dto.RagResponse;
import com.secureshield.modules.ai.rag.service.RagService;
import jakarta.validation.Valid;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.UUID;

@RestController
@RequestMapping("/api/v1/ai/rag")
public class RagController {

    private final RagService ragService;

    public RagController(RagService ragService) {
        this.ragService = ragService;
    }

    @PostMapping("/ask")
    public RagResponse ask(Authentication authentication, @Valid @RequestBody RagRequest request) {
        UUID userId = authentication != null ? UUID.fromString(authentication.getName()) : null;
        return ragService.ask(userId, request);
    }
}
