package com.secureshield.modules.catalogue.entity;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.UUID;

@Entity
@Table(name = "insurance_plans")
public class InsurancePlan {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private String tier;

    @Column(name = "base_premium", nullable = false, precision = 12, scale = 2)
    private BigDecimal basePremium;

    @Column(name = "min_sum_insured", nullable = false, precision = 14, scale = 2)
    private BigDecimal minSumInsured;

    @Column(name = "max_sum_insured", nullable = false, precision = 14, scale = 2)
    private BigDecimal maxSumInsured;

    @Column(name = "waiting_period_days", nullable = false)
    private int waitingPeriodDays;

    @Column(name = "co_pay_percent", nullable = false, precision = 5, scale = 2)
    private BigDecimal coPayPercent;

    @Column(name = "room_rent_limit", nullable = false)
    private String roomRentLimit;

    @Column(nullable = false)
    private boolean active = true;

    public UUID getId() { return id; }
    public String getCode() { return code; }
    public String getName() { return name; }
    public String getTier() { return tier; }
    public BigDecimal getBasePremium() { return basePremium; }
    public BigDecimal getMinSumInsured() { return minSumInsured; }
    public BigDecimal getMaxSumInsured() { return maxSumInsured; }
    public int getWaitingPeriodDays() { return waitingPeriodDays; }
    public BigDecimal getCoPayPercent() { return coPayPercent; }
    public String getRoomRentLimit() { return roomRentLimit; }
    public boolean isActive() { return active; }
}
