package com.secureshield.modules.quote.service;

import com.secureshield.modules.quote.entity.Quote;
import com.secureshield.modules.quote.repository.QuoteRepository;
import com.secureshield.modules.rating.dto.RatingBreakdown;
import com.secureshield.modules.rating.dto.RatingRequest;
import com.secureshield.modules.rating.service.RatingService;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.time.OffsetDateTime;
import java.util.UUID;

@Service
public class QuoteService {

    private final QuoteRepository quoteRepository;
    private final RatingService ratingService;

    public QuoteService(QuoteRepository quoteRepository, RatingService ratingService) {
        this.quoteRepository = quoteRepository;
        this.ratingService = ratingService;
    }

    @Transactional
    public Quote createQuote(UUID userId, RatingRequest request) {
        RatingBreakdown breakdown = ratingService.calculatePremium(request);

        Quote quote = new Quote();
        quote.setUserId(userId);
        quote.setPlanId(request.planId());
        quote.setSumInsured(breakdown.sumInsured());
        quote.setCalculatedPremium(breakdown.totalAnnualPremium());
        quote.setPrimaryApplicantAge(request.primaryApplicantAge());
        quote.setFamilyMembersCount(request.familyMembersCount());
        quote.setStatus("ACTIVE");
        quote.setExpiresAt(OffsetDateTime.now().plusDays(15));

        return quoteRepository.save(quote);
    }

    public Quote getQuote(UUID quoteId) {
        return quoteRepository.findById(quoteId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Quote not found"));
    }
}
