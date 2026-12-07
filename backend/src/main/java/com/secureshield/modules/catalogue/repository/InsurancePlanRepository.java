package com.secureshield.modules.catalogue.repository;

import com.secureshield.modules.catalogue.entity.InsurancePlan;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.UUID;

public interface InsurancePlanRepository extends JpaRepository<InsurancePlan, UUID> {
    List<InsurancePlan> findByActiveTrueOrderByBasePremiumAsc();
}
