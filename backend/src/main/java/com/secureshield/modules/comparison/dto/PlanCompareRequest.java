package com.secureshield.modules.comparison.dto;

import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;

import java.util.List;
import java.util.UUID;

public record PlanCompareRequest(
        @NotEmpty @Size(min = 2, max = 3) List<UUID> planIds
) {}
