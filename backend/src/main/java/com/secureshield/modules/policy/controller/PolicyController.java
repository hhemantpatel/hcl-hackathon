package com.secureshield.modules.policy.controller;

import com.secureshield.modules.policy.dto.IssuePolicyRequest;
import com.secureshield.modules.policy.entity.Policy;
import com.secureshield.modules.policy.service.PolicyService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/policies")
public class PolicyController {

    private final PolicyService policyService;

    public PolicyController(PolicyService policyService) {
        this.policyService = policyService;
    }

    @PostMapping("/issue")
    @ResponseStatus(HttpStatus.CREATED)
    public Policy issue(Authentication authentication, @Valid @RequestBody IssuePolicyRequest request) {
        UUID userId = UUID.fromString(authentication.getName());
        return policyService.issuePolicy(userId, request.proposalId());
    }

    @GetMapping
    public List<Policy> list(Authentication authentication) {
        UUID userId = UUID.fromString(authentication.getName());
        return policyService.listUserPolicies(userId);
    }

    @GetMapping("/{id}")
    public Policy get(@PathVariable UUID id) {
        return policyService.getPolicy(id);
    }
}
