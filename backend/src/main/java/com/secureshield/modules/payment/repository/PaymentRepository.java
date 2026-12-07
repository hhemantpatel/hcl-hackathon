package com.secureshield.modules.payment.repository;

import com.secureshield.modules.payment.entity.Payment;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;
import java.util.UUID;

public interface PaymentRepository extends JpaRepository<Payment, UUID> {
    Optional<Payment> findByProposalIdAndStatus(UUID proposalId, String status);
}
