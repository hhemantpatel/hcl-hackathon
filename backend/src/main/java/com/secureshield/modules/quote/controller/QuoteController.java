package com.secureshield.modules.quote.controller;

import com.secureshield.modules.quote.entity.Quote;
import com.secureshield.modules.quote.service.QuoteService;
import com.secureshield.modules.rating.dto.RatingRequest;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.UUID;

@RestController
@RequestMapping("/api/v1/quotes")
public class QuoteController {

    private final QuoteService quoteService;

    public QuoteController(QuoteService quoteService) {
        this.quoteService = quoteService;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Quote createQuote(Authentication authentication, @Valid @RequestBody RatingRequest request) {
        UUID userId = UUID.fromString(authentication.getName());
        return quoteService.createQuote(userId, request);
    }

    @GetMapping("/{id}")
    public Quote getQuote(@PathVariable UUID id) {
        return quoteService.getQuote(id);
    }
}
