package com.secureshield.modules.catalogue.service;

import com.secureshield.modules.catalogue.dto.PlanResponse;
import com.secureshield.modules.catalogue.entity.InsurancePlan;
import com.secureshield.modules.catalogue.entity.PlanWording;
import com.secureshield.modules.catalogue.repository.InsurancePlanRepository;
import com.secureshield.modules.catalogue.repository.PlanWordingRepository;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;
import java.util.UUID;

@Service
public class CatalogueService {

    private final InsurancePlanRepository planRepository;
    private final PlanWordingRepository wordingRepository;

    public CatalogueService(InsurancePlanRepository planRepository, PlanWordingRepository wordingRepository) {
        this.planRepository = planRepository;
        this.wordingRepository = wordingRepository;
    }

    public List<PlanResponse> listActivePlans() {
        return planRepository.findByActiveTrueOrderByBasePremiumAsc().stream()
                .map(this::toResponse)
                .toList();
    }

    public PlanResponse getPlan(UUID planId) {
        InsurancePlan plan = planRepository.findById(planId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Plan not found"));
        return toResponse(plan);
    }

    public List<PlanResponse> comparePlans(List<UUID> planIds) {
        return planRepository.findAllById(planIds).stream()
                .map(this::toResponse)
                .toList();
    }

    private PlanResponse toResponse(InsurancePlan plan) {
        String latestVersion = wordingRepository.findByPlanIdOrderByEffectiveFromDesc(plan.getId())
                .stream()
                .findFirst()
                .map(PlanWording::getVersion)
                .orElse("v1.0");
        return new PlanResponse(
                plan.getId(),
                plan.getCode(),
                plan.getName(),
                plan.getTier(),
                plan.getBasePremium(),
                plan.getMinSumInsured(),
                plan.getMaxSumInsured(),
                plan.getWaitingPeriodDays(),
                plan.getCoPayPercent(),
                plan.getRoomRentLimit(),
                latestVersion
        );
    }
}
