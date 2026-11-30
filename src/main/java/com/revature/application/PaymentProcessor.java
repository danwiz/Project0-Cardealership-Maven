package com.revature.application;

import com.revature.cardealer.PaymentTransaction;

/** Atomic boundary for applying a payment to one customer ownership plan. */
public interface PaymentProcessor {
    PaymentTransaction record(String customerName, long ownershipId, int amount);

    /** A backend must explicitly support the keyed operation; never fall back to an unkeyed debit. */
    default PaymentTransaction recordIdempotent(String customerName, long ownershipId, int amount, String requestId) {
        throw new UnsupportedOperationException("keyed payments not supported by this backend");
    }
}
