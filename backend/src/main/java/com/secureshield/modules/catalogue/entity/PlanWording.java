package com.secureshield.modules.catalogue.entity;

import jakarta.persistence.*;
import java.time.LocalDate;
import java.util.UUID;

@Entity
@Table(name = "plan_wordings")
public class PlanWording {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "plan_id", nullable = false)
    private UUID planId;

    @Column(nullable = false)
    private String version;

    @Column(name = "effective_from", nullable = false)
    private LocalDate effectiveFrom;

    @Column(nullable = false, columnDefinition = "TEXT")
    private String content;

    public UUID getId() { return id; }
    public UUID getPlanId() { return planId; }
    public String getVersion() { return version; }
    public LocalDate getEffectiveFrom() { return effectiveFrom; }
    public String getContent() { return content; }
}
