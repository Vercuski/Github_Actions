package com.example.bank;

/** Records {@link Account} movements. */
public interface Ledger {
    /**
     * Record an entry.
     * @param account the account
     */
    void record(Account account);
}
