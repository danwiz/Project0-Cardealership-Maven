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
import com.revature.repository.LedgerPaymentTransactionRepository;
import com.revature.repository.OwnershipRepository;
import com.revature.repository.PaymentTransactionRepository;

/** Internal ephemeral adapter: distinct owner stores, shared monotonic ownership ID allocator.
 *  Public command/query services remain responsible for verified actor authorization.
 */
final class InMemoryCustomerScopeStore {
    private final DealershipApplicationContext context;
    private final Map<String, Scope> scopes = new HashMap<>();
    private final AtomicLong nextOwnershipId = new AtomicLong(1);

    InMemoryCustomerScopeStore(DealershipApplicationContext context) {
        this.context = Objects.requireNonNull(context, "context");
    }

    private synchronized Scope scope(String username) {
        Objects.requireNonNull(username, "username");
        if (username.isBlank() || !username.equals(username.trim())) {
            throw new IllegalArgumentException("exact customer username required");
        }
        if (context.getAccountRepository().findByUsername(username)
                .filter(account -> account.getRole() == AccountRole.CUSTOMER).isEmpty()) {
            throw new IllegalArgumentException("unknown customer");
        }
        return scopes.computeIfAbsent(username, Scope::new);
    }

    OwnershipRepository ownership(String username) { return scope(username).ownership; }
    PaymentTransactionRepository payments(String username) { return scope(username).payments; }
    PaymentProcessor processor(String username) { return scope(username).processor; }

    private final class Scope {
        private final String username;
        private final List<OwnedVehicle> vehicles = new ArrayList<>();
        private final Payments ledger = new Payments();
        private final PaymentTransactionRepository payments = new LedgerPaymentTransactionRepository(ledger);
        private final OwnershipRepository ownership = new OwnershipRepository() {
            @Override public List<OwnedVehicle> findAll() {
                synchronized (Scope.this) {
                    return Collections.unmodifiableList(new ArrayList<>(vehicles));
                }
            }

            @Override public void add(Car car, int price, int months) { add(null, car, price, months); }

            @Override public void add(String contract, Car car, int price, int months) {
                synchronized (Scope.this) {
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

        Scope(String username) {
            this.username = username;
            InMemoryPaymentProcessor delegate = new InMemoryPaymentProcessor(ownership, payments);
            processor = (customer, id, amount) -> {
                synchronized (Scope.this) {
                    if (!this.username.equals(customer)) throw new SecurityException("customer scope mismatch");
                    return delegate.record(customer, id, amount);
                }
            };
        }
    }
}
