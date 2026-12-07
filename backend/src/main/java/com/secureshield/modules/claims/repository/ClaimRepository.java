package com.secureshield.modules.claims.repository;

import com.secureshield.modules.claims.entity.Claim;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.UUID;

public interface ClaimRepository extends JpaRepository<Claim, UUID> {
}
