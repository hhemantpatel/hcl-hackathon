package com.secureshield.modules.proposal.controller;

import com.secureshield.modules.proposal.dto.ProposalRequest;
import com.secureshield.modules.proposal.entity.Proposal;
import com.secureshield.modules.proposal.service.ProposalService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.UUID;

@RestController
@RequestMapping("/api/v1/proposals")
public class ProposalController {

    private final ProposalService proposalService;

    public ProposalController(ProposalService proposalService) {
        this.proposalService = proposalService;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Proposal submit(Authentication authentication, @Valid @RequestBody ProposalRequest request) {
        UUID userId = UUID.fromString(authentication.getName());
        return proposalService.submitProposal(userId, request);
    }

    @GetMapping("/{id}")
    public Proposal get(@PathVariable UUID id) {
        return proposalService.getProposal(id);
    }
}
