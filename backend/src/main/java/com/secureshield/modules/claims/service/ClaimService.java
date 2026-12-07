package com.secureshield.modules.claims.service;

import com.secureshield.modules.claims.dto.ClaimDocumentRequest;
import com.secureshield.modules.claims.dto.ClaimRequest;
import com.secureshield.modules.claims.entity.Claim;
import com.secureshield.modules.claims.entity.ClaimDocument;
import com.secureshield.modules.claims.repository.ClaimDocumentRepository;
import com.secureshield.modules.claims.repository.ClaimRepository;
import com.secureshield.modules.policy.entity.Policy;
import com.secureshield.modules.policy.repository.PolicyRepository;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.util.UUID;

@Service
public class ClaimService {

    private final ClaimRepository claimRepository;
    private final ClaimDocumentRepository documentRepository;
    private final PolicyRepository policyRepository;

    public ClaimService(
            ClaimRepository claimRepository,
            ClaimDocumentRepository documentRepository,
            PolicyRepository policyRepository) {
        this.claimRepository = claimRepository;
        this.documentRepository = documentRepository;
        this.policyRepository = policyRepository;
    }

    @Transactional
    public Claim submitClaim(ClaimRequest request) {
        Policy policy = policyRepository.findById(request.policyId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Policy not found"));

        if (!"ACTIVE".equals(policy.getStatus())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Policy is not ACTIVE");
        }
        if (request.claimedAmount().compareTo(policy.getSumInsured()) > 0) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Claimed amount exceeds sum insured");
        }

        Claim claim = new Claim();
        claim.setPolicyId(policy.getId());
        claim.setClaimedAmount(request.claimedAmount());
        claim.setStatus("SUBMITTED");
        claim.setDescription(request.description().trim());
        return claimRepository.save(claim);
    }

    @Transactional
    public ClaimDocument addDocument(UUID claimId, ClaimDocumentRequest request) {
        claimRepository.findById(claimId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Claim not found"));

        ClaimDocument doc = new ClaimDocument();
        doc.setClaimId(claimId);
        doc.setFileName(request.fileName().trim());
        doc.setDocumentType(request.documentType().trim().toUpperCase());
        doc.setStorageKey("synthetic-docs/" + claimId + "/" + request.fileName().trim());
        return documentRepository.save(doc);
    }

    public Claim getClaim(UUID claimId) {
        return claimRepository.findById(claimId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Claim not found"));
    }
}
