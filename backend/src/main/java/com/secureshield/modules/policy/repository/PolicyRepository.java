package com.secureshield.modules.policy.repository;

import com.secureshield.modules.policy.entity.Policy;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.UUID;

public interface PolicyRepository extends JpaRepository<Policy, UUID> {
    List<Policy> findByUserId(UUID userId);
    boolean existsByProposalId(UUID proposalId);
}
