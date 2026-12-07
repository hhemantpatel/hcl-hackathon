package com.secureshield.modules.claims.controller;

import com.secureshield.modules.claims.dto.ClaimDocumentRequest;
import com.secureshield.modules.claims.dto.ClaimRequest;
import com.secureshield.modules.claims.entity.Claim;
import com.secureshield.modules.claims.entity.ClaimDocument;
import com.secureshield.modules.claims.service.ClaimService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.UUID;

@RestController
@RequestMapping("/api/v1/claims")
public class ClaimController {

    private final ClaimService claimService;

    public ClaimController(ClaimService claimService) {
        this.claimService = claimService;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Claim submit(@Valid @RequestBody ClaimRequest request) {
        return claimService.submitClaim(request);
    }

    @PostMapping("/{id}/documents")
    @ResponseStatus(HttpStatus.CREATED)
    public ClaimDocument addDocument(@PathVariable UUID id, @Valid @RequestBody ClaimDocumentRequest request) {
        return claimService.addDocument(id, request);
    }

    @GetMapping("/{id}")
    public Claim get(@PathVariable UUID id) {
        return claimService.getClaim(id);
    }
}
