package com.secureshield.modules.payment.service;

import com.secureshield.modules.payment.dto.SandboxPaymentRequest;
import com.secureshield.modules.payment.entity.Payment;
import com.secureshield.modules.payment.repository.PaymentRepository;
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
public class PaymentService {

    private final PaymentRepository paymentRepository;
    private final ProposalRepository proposalRepository;
    private final QuoteRepository quoteRepository;

    public PaymentService(
            PaymentRepository paymentRepository,
            ProposalRepository proposalRepository,
            QuoteRepository quoteRepository) {
        this.paymentRepository = paymentRepository;
        this.proposalRepository = proposalRepository;
        this.quoteRepository = quoteRepository;
    }

    @Transactional
    public Payment processSandboxPayment(SandboxPaymentRequest request) {
        Proposal proposal = proposalRepository.findById(request.proposalId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Proposal not found"));

        if (!"APPROVED".equals(proposal.getUnderwritingStatus())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Proposal must be APPROVED before payment");
        }

        Quote quote = quoteRepository.findById(proposal.getQuoteId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Quote not found"));

        Payment payment = new Payment();
        payment.setProposalId(proposal.getId());
        payment.setAmount(quote.getCalculatedPremium());
        payment.setStatus(request.simulateFailure() ? "FAILED" : "SUCCESS");
        payment.setSandboxTxnRef("SBX-" + UUID.randomUUID().toString().substring(0, 12).toUpperCase());

        return paymentRepository.save(payment);
    }
}
