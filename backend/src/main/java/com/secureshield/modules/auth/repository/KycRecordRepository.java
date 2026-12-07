package com.secureshield.modules.auth.repository;

import com.secureshield.modules.auth.entity.KycRecord;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.UUID;

public interface KycRecordRepository extends JpaRepository<KycRecord, UUID> {
    List<KycRecord> findByUserId(UUID userId);
}
