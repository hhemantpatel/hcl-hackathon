package com.secureshield.modules.comparison.controller;

import com.secureshield.modules.catalogue.dto.PlanResponse;
import com.secureshield.modules.catalogue.service.CatalogueService;
import com.secureshield.modules.comparison.dto.PlanCompareRequest;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/v1/plans")
public class ComparisonController {

    private final CatalogueService catalogueService;

    public ComparisonController(CatalogueService catalogueService) {
        this.catalogueService = catalogueService;
    }

    @PostMapping("/compare")
    public List<PlanResponse> compare(@Valid @RequestBody PlanCompareRequest request) {
        return catalogueService.comparePlans(request.planIds());
    }
}
