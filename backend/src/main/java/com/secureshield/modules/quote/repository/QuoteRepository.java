package com.secureshield.modules.quote.repository;

import com.secureshield.modules.quote.entity.Quote;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.UUID;

public interface QuoteRepository extends JpaRepository<Quote, UUID> {
}
