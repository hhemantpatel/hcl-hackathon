package com.secureshield.modules.catalogue.controller;

import com.secureshield.modules.catalogue.dto.PlanResponse;
import com.secureshield.modules.catalogue.service.CatalogueService;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/plans")
public class CatalogueController {

    private final CatalogueService catalogueService;

    public CatalogueController(CatalogueService catalogueService) {
        this.catalogueService = catalogueService;
    }

    @GetMapping
    public List<PlanResponse> listPlans() {
        return catalogueService.listActivePlans();
    }

    @GetMapping("/{id}")
    public PlanResponse getPlan(@PathVariable UUID id) {
        return catalogueService.getPlan(id);
    }
}
