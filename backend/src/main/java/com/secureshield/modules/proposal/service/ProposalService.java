package com.secureshield.modules.proposal.service;

import com.secureshield.modules.proposal.dto.ProposalRequest;
import com.secureshield.modules.proposal.entity.Proposal;
import com.secureshield.modules.proposal.repository.ProposalRepository;
import com.secureshield.modules.quote.entity.Quote;
import com.secureshield.modules.quote.repository.QuoteRepository;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.util.UUID;

@Service
public class ProposalService {

    private final ProposalRepository proposalRepository;
    private final QuoteRepository quoteRepository;

    public ProposalService(ProposalRepository proposalRepository, QuoteRepository quoteRepository) {
        this.proposalRepository = proposalRepository;
        this.quoteRepository = quoteRepository;
    }

    @Transactional
    public Proposal submitProposal(UUID userId, ProposalRequest request) {
        Quote quote = quoteRepository.findById(request.quoteId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Quote not found"));

        Proposal proposal = new Proposal();
        proposal.setQuoteId(quote.getId());
        proposal.setUserId(userId);
        proposal.setHasPreExistingCondition(request.hasPreExistingCondition());
        proposal.setSmoker(request.smoker());
        proposal.setHealthNotes(request.healthNotes());

        if (request.hasPreExistingCondition() || request.smoker() || quote.getPrimaryApplicantAge() > 60) {
            proposal.setUnderwritingStatus("REFERRED_TO_UNDERWRITER");
            proposal.setUnderwritingNotes("Flagged for manual underwriting review due to declared risk factors.");
        } else {
            proposal.setUnderwritingStatus("APPROVED");
            proposal.setUnderwritingNotes("Auto-approved under standard underwriting rules.");
        }

        return proposalRepository.save(proposal);
    }

    public Proposal getProposal(UUID proposalId) {
        return proposalRepository.findById(proposalId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Proposal not found"));
    }
}
