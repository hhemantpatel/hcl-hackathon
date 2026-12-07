package com.secureshield.modules.payment.controller;

import com.secureshield.modules.payment.dto.SandboxPaymentRequest;
import com.secureshield.modules.payment.entity.Payment;
import com.secureshield.modules.payment.service.PaymentService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/v1/payments")
public class PaymentController {

    private final PaymentService paymentService;

    public PaymentController(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @PostMapping("/sandbox")
    @ResponseStatus(HttpStatus.CREATED)
    public Payment pay(@Valid @RequestBody SandboxPaymentRequest request) {
        return paymentService.processSandboxPayment(request);
    }
}
