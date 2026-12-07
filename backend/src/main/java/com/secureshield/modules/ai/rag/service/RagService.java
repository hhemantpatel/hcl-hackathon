package com.secureshield.modules.ai.rag.service;

import com.secureshield.modules.ai.rag.dto.RagRequest;
import com.secureshield.modules.ai.rag.dto.RagResponse;
import com.secureshield.modules.audit.service.AuditService;
import com.secureshield.modules.catalogue.entity.PlanWording;
import com.secureshield.modules.catalogue.repository.PlanWordingRepository;
import org.springframework.stereotype.Service;

import java.util.Arrays;
import java.util.List;
import java.util.UUID;

@Service
public class RagService {

    private final PlanWordingRepository wordingRepository;
    private final AuditService auditService;

    public RagService(PlanWordingRepository wordingRepository, AuditService auditService) {
        this.wordingRepository = wordingRepository;
        this.auditService = auditService;
    }

    public RagResponse ask(UUID userId, RagRequest request) {
        String targetVersion = (request.wordingVersion() != null && !request.wordingVersion().isBlank())
                ? request.wordingVersion().trim()
                : "v1.0";

        List<String> keywords = Arrays.stream(request.question().toLowerCase().split("\\W+"))
                .filter(w -> w.length() >= 4)
                .toList();

        List<PlanWording> matchedWordings = wordingRepository.findAll().stream()
                .filter(w -> targetVersion.equalsIgnoreCase(w.getVersion()))
                .filter(w -> keywords.isEmpty() || keywords.stream().anyMatch(k -> w.getContent().toLowerCase().contains(k)))
                .toList();

        if (matchedWordings.isEmpty()) {
            String refusal = "I can only answer from approved policy wordings (" + targetVersion + "). No matching clause was found for your question.";
            auditService.logAiInteraction(userId, "AI-B_RAG", request.question(), refusal, true);
            return new RagResponse(refusal, targetVersion, false, List.of());
        }

        List<RagResponse.Citation> citations = matchedWordings.stream()
                .map(w -> new RagResponse.Citation(w.getVersion(), w.getContent()))
                .toList();

        String answer = "Based on policy wording " + targetVersion + ": " + matchedWordings.get(0).getContent();
        auditService.logAiInteraction(userId, "AI-B_RAG", request.question(), answer, false);

        return new RagResponse(answer, targetVersion, true, citations);
    }
}
