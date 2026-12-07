package com.secureshield.modules.auth.service;

import com.secureshield.modules.auth.dto.KycResponse;
import com.secureshield.modules.auth.dto.KycVerifyRequest;
import com.secureshield.modules.auth.entity.KycRecord;
import com.secureshield.modules.auth.entity.User;
import com.secureshield.modules.auth.repository.KycRecordRepository;
import com.secureshield.modules.auth.repository.UserRepository;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.util.UUID;

@Service
public class KycService {

    private final UserRepository userRepository;
    private final KycRecordRepository kycRecordRepository;

    public KycService(UserRepository userRepository, KycRecordRepository kycRecordRepository) {
        this.userRepository = userRepository;
        this.kycRecordRepository = kycRecordRepository;
    }

    @Transactional
    public KycResponse verifyKyc(UUID userId, KycVerifyRequest request) {
        User user = userRepository.findById(userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "User not found"));

        String raw = request.documentNumber().trim();
        String masked = raw.length() <= 4
                ? "****"
                : "*".repeat(raw.length() - 4) + raw.substring(raw.length() - 4);

        KycRecord record = new KycRecord();
        record.setUserId(userId);
        record.setDocumentType(request.documentType().trim().toUpperCase());
        record.setDocumentNumberMasked(masked);
        record.setStatus("VERIFIED");

        KycRecord saved = kycRecordRepository.save(record);
        user.setKycVerified(true);
        userRepository.save(user);

        return new KycResponse(
                saved.getId(),
                saved.getUserId(),
                saved.getDocumentType(),
                saved.getDocumentNumberMasked(),
                saved.getStatus(),
                saved.getVerifiedAt()
        );
    }
}
