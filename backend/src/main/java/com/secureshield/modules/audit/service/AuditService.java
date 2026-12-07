package com.secureshield.modules.audit.service;

import com.secureshield.modules.audit.entity.AiAuditLog;
import com.secureshield.modules.audit.repository.AiAuditLogRepository;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.UUID;

@Service
public class AuditService {

    private final AiAuditLogRepository repository;

    public AuditService(AiAuditLogRepository repository) {
        this.repository = repository;
    }

    public void logAiInteraction(UUID userId, String module, String promptSummary, String responseSummary, boolean guardrailTriggered) {
        AiAuditLog log = new AiAuditLog();
        log.setUserId(userId);
        log.setModule(module);
        log.setPromptSummary(promptSummary);
        log.setResponseSummary(responseSummary);
        log.setGuardrailTriggered(guardrailTriggered);
        repository.save(log);
    }

    public List<AiAuditLog> getRecentLogs() {
        return repository.findTop50ByOrderByCreatedAtDesc();
    }
}
