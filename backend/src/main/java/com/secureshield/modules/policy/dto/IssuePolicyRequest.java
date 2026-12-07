package com.secureshield.modules.policy.dto;

import jakarta.validation.constraints.NotNull;
import java.util.UUID;

public record IssuePolicyRequest(@NotNull UUID proposalId) {}
