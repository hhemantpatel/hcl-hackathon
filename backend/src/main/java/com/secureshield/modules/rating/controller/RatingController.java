package com.secureshield.modules.rating.controller;

import com.secureshield.modules.rating.dto.RatingBreakdown;
import com.secureshield.modules.rating.dto.RatingRequest;
import com.secureshield.modules.rating.service.RatingService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/rating")
public class RatingController {

    private final RatingService ratingService;

    public RatingController(RatingService ratingService) {
        this.ratingService = ratingService;
    }

    @PostMapping("/calculate")
    public RatingBreakdown calculate(@Valid @RequestBody RatingRequest request) {
        return ratingService.calculatePremium(request);
    }
}
