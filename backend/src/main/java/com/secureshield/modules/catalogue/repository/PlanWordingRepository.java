package com.secureshield.modules.catalogue.repository;

import com.secureshield.modules.catalogue.entity.PlanWording;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.UUID;

public interface PlanWordingRepository extends JpaRepository<PlanWording, UUID> {
    List<PlanWording> findByPlanIdOrderByEffectiveFromDesc(UUID planId);
}
