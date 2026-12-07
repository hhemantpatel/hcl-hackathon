package com.secureshield.modules.audit.controller;

import com.secureshield.modules.audit.entity.AiAuditLog;
import com.secureshield.modules.audit.service.AuditService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api/v1/audit")
public class AuditController {

    private final AuditService auditService;

    public AuditController(AuditService auditService) {
        this.auditService = auditService;
    }

    @GetMapping("/logs")
    public List<AiAuditLog> recentLogs() {
        return auditService.getRecentLogs();
    }
}
