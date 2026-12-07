package com.secureshield.modules.proposal.repository;

import com.secureshield.modules.proposal.entity.Proposal;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.UUID;

public interface ProposalRepository extends JpaRepository<Proposal, UUID> {
}
