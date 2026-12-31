package com.example.bank;

import org.missing.Annotation;

/**
 * A bank account. See {@link Ledger}.
 */
@Annotation
public class Account {
    private long cents;

    /**
     * Deposit money.
     *
     * @param amount the amount in cents
     * @return the new balance
     * @throws IllegalArgumentException if {@code amount} is negative
     */
    public long deposit(long amount) {
        if (amount < 0) throw new IllegalArgumentException("negative");
        return cents += amount;
    }
}
