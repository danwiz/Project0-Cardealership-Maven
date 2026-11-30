package com.revature.application;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicLong;

import com.revature.cardealer.AccountRole;
import com.revature.cardealer.Car;
import com.revature.cardealer.DealershipApplicationContext;
import com.revature.cardealer.OwnedVehicle;
import com.revature.cardealer.PaymentPlan;
import com.revature.cardealer.Payments;
import com.revature.cardealer.User;
import com.revature.cardealer.PaymentTransaction;
import com.revature.repository.OwnershipRepository;
import com.revature.repository.PaymentTransactionRepository;
import com.revature.service.UserAccountRepository;

/** Internal ephemeral adapter: distinct owner stores, shared monotonic ownership ID allocator.
 *  Public command/query services remain responsible for verified actor authorization.
 */
final class InMemoryCustomerScopeStore {
    private final DealershipApplicationContext context;
    private final UserAccountRepository accounts;
    private final Map<String, Scope> scopes = new HashMap<>();
    private final AtomicLong nextOwnershipId = new AtomicLong(1);

    InMemoryCustomerScopeStore(DealershipApplicationContext context, UserAccountRepository accounts) {
        this.context = Objects.requireNonNull(context, "context");
        this.accounts = Objects.requireNonNull(accounts, "accounts");
    }

    private Scope scope(String username) {
        synchronized (accounts) {
        Objects.requireNonNull(username, "username");
        if (username.isBlank() || !username.equals(username.trim())) {
            throw new IllegalArgumentException("exact customer username required");
        }
        User account = context.getAccountRepository().findByUsername(username)
                .filter(current -> current.getRole() == AccountRole.CUSTOMER)
                .orElseThrow(() -> new IllegalArgumentException("unknown customer"));
        String accountId = Objects.requireNonNull(account.getAccountId(), "missing permanent account identity");
        return scopes.computeIfAbsent(accountId, id -> new Scope(username, id));
        }
    }

    OwnershipRepository ownership(String username) { return scope(username).ownership; }
    PaymentTransactionRepository payments(String username) { return scope(username).payments; }
    PaymentProcessor processor(String username) { return scope(username).processor; }

    private final class Scope {
        private final String username;
        private final String accountId;

        private void requireCurrentOwner() {
            if (context.getAccountRepository().findByUsername(username)
                    .filter(current -> current.getRole() == AccountRole.CUSTOMER
                            && accountId.equals(current.getAccountId())).isEmpty()) {
                throw new SecurityException("customer identity retired or unavailable");
            }
        }
        private final List<OwnedVehicle> vehicles = new ArrayList<>();
        private final Payments ledger = new Payments();
        private final PaymentTransactionRepository payments = new PaymentTransactionRepository() {
            @Override public List<PaymentTransaction> findAll() {
                synchronized (accounts) {
                    requireCurrentOwner();
                    return ledger.getTransactions();
                }
            }
            @Override public Payments ledger() {
                synchronized (accounts) {
                    requireCurrentOwner();
                    return ledger;
                }
            }
        };
        private final OwnershipRepository ownership = new OwnershipRepository() {
            @Override public List<OwnedVehicle> findAll() {
                synchronized (accounts) {
                    requireCurrentOwner();
                    return Collections.unmodifiableList(new ArrayList<>(vehicles));
                }
            }

            @Override public void add(Car car, int price, int months) { add(null, car, price, months); }

            @Override public void add(String contract, Car car, int price, int months) {
                synchronized (accounts) {
                    requireCurrentOwner();
                    if (contract != null && vehicles.stream().anyMatch(v -> v.getContractId().filter(contract::equals).isPresent())) {
                        throw new IllegalArgumentException("duplicate acquisition contract");
                    }
                    OwnedVehicle vehicle = new OwnedVehicle(nextOwnershipId.getAndIncrement(), contract,
                            Objects.requireNonNull(car, "car"), new PaymentPlan(price, months));
                    int total = price;
                    for (OwnedVehicle existing : vehicles) {
                        total = Math.addExact(total, existing.getPaymentPlan().getPurchasePrice());
                    }
                    ledger.setAmtOwed(total);
                    vehicles.add(vehicle);
                }
            }

            @Override public void replaceAll(List<OwnedVehicle> records) {
                throw new UnsupportedOperationException("unscoped snapshot replacement is disabled");
            }
        };
        private final PaymentProcessor processor;

        Scope(String username, String accountId) {
            this.username = username;
            this.accountId = accountId;
            InMemoryPaymentProcessor delegate = new InMemoryPaymentProcessor(ownership, payments);
            processor = (customer, id, amount) -> {
                synchronized (accounts) {
                    requireCurrentOwner();
                    if (!this.username.equals(customer)) throw new SecurityException("customer scope mismatch");
                    return delegate.record(customer, id, amount);
                }
            };
        }
    }
}
