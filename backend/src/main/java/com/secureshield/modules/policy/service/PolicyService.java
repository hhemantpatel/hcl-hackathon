package com.secureshield.modules.policy.service;

import com.secureshield.modules.catalogue.entity.PlanWording;
import com.secureshield.modules.catalogue.repository.PlanWordingRepository;
import com.secureshield.modules.payment.repository.PaymentRepository;
import com.secureshield.modules.policy.entity.Policy;
import com.secureshield.modules.policy.repository.PolicyRepository;
import com.secureshield.modules.proposal.entity.Proposal;
import com.secureshield.modules.proposal.repository.ProposalRepository;
import com.secureshield.modules.quote.entity.Quote;
import com.secureshield.modules.quote.repository.QuoteRepository;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

@Service
public class PolicyService {

    private final PolicyRepository policyRepository;
    private final ProposalRepository proposalRepository;
    private final QuoteRepository quoteRepository;
    private final PaymentRepository paymentRepository;
    private final PlanWordingRepository wordingRepository;

    public PolicyService(
            PolicyRepository policyRepository,
            ProposalRepository proposalRepository,
            QuoteRepository quoteRepository,
            PaymentRepository paymentRepository,
            PlanWordingRepository wordingRepository) {
        this.policyRepository = policyRepository;
        this.proposalRepository = proposalRepository;
        this.quoteRepository = quoteRepository;
        this.paymentRepository = paymentRepository;
        this.wordingRepository = wordingRepository;
    }

    @Transactional
    public Policy issuePolicy(UUID userId, UUID proposalId) {
        if (policyRepository.existsByProposalId(proposalId)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Policy already issued for this proposal");
        }

        Proposal proposal = proposalRepository.findById(proposalId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Proposal not found"));

        paymentRepository.findByProposalIdAndStatus(proposalId, "SUCCESS")
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.BAD_REQUEST, "Successful payment required before policy issuance"));

        Quote quote = quoteRepository.findById(proposal.getQuoteId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Quote not found"));

        String wordingVersion = wordingRepository.findByPlanIdOrderByEffectiveFromDesc(quote.getPlanId())
                .stream()
                .findFirst()
                .map(PlanWording::getVersion)
                .orElse("v1.0");

        Policy policy = new Policy();
        policy.setProposalId(proposalId);
        policy.setUserId(userId);
        policy.setPlanId(quote.getPlanId());
        policy.setPolicyNumber("SS-" + UUID.randomUUID().toString().substring(0, 8).toUpperCase());
        policy.setWordingVersion(wordingVersion);
        policy.setSumInsured(quote.getSumInsured());
        policy.setAnnualPremium(quote.getCalculatedPremium());
        policy.setStartDate(LocalDate.now());
        policy.setEndDate(LocalDate.now().plusYears(1));
        policy.setStatus("ACTIVE");

        return policyRepository.save(policy);
    }

    public List<Policy> listUserPolicies(UUID userId) {
        return policyRepository.findByUserId(userId);
    }

    public Policy getPolicy(UUID policyId) {
        return policyRepository.findById(policyId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Policy not found"));
    }
}
