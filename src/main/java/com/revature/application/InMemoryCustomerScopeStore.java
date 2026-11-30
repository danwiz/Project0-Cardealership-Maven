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

    private static Car copyCar(Car car) {
        return new Car(car.getCarMake(), car.getCarModel(), car.getCarYear());
    }

    private static OwnedVehicle copyVehicle(OwnedVehicle vehicle) {
        PaymentPlan original = vehicle.getPaymentPlan();
        PaymentPlan plan = new PaymentPlan(original.getPurchasePrice(), original.getTermMonths());
        if (original.getAmountPaid() > 0) plan.recordPayment(original.getAmountPaid());
        return new OwnedVehicle(vehicle.getOwnershipId(), vehicle.getContractId().orElse(null),
                copyCar(vehicle.getVehicle()), plan);
    }

    private static final int MAX_REPLAY_CLAIMS_PER_OWNER = 10_000;

    private static final class ReplayClaim {
        final long ownershipId;
        final int amount;
        final PaymentTransaction receipt;
        ReplayClaim(long ownershipId, int amount, PaymentTransaction receipt) {
            this.ownershipId = ownershipId;
            this.amount = amount;
            this.receipt = receipt;
        }
    }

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
        private Payments ledger = Payments.withUniqueTransactionIds();
        private final Map<String, ReplayClaim> replayClaims = new HashMap<>();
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
                    return ledger.snapshot();
                }
            }
        };
        private final OwnershipRepository ownership = new OwnershipRepository() {
            @Override public List<OwnedVehicle> findAll() {
                synchronized (accounts) {
                    requireCurrentOwner();
                    List<OwnedVehicle> copies = new ArrayList<>();
                    for (OwnedVehicle vehicle : vehicles) copies.add(copyVehicle(vehicle));
                    return Collections.unmodifiableList(copies);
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
                            copyCar(Objects.requireNonNull(car, "car")), new PaymentPlan(price, months));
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
            processor = new PaymentProcessor() {
                @Override public PaymentTransaction record(String customer, long id, int amount) {
                    return recordScoped(customer, id, amount, null);
                }
                @Override public PaymentTransaction recordIdempotent(String customer, long id, int amount, String requestId) {
                    if (requestId == null || !requestId.matches("[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")) {
                        throw new IllegalArgumentException("invalid payment request identity");
                    }
                    return recordScoped(customer, id, amount, requestId);
                }
            };
        }

        private PaymentTransaction recordScoped(String customer, long id, int amount, String requestId) {
            synchronized (accounts) {
                    requireCurrentOwner();
                    if (!this.username.equals(customer)) throw new SecurityException("customer scope mismatch");
                    if (requestId != null) {
                        ReplayClaim existing = replayClaims.get(requestId);
                        if (existing != null) {
                            if (existing.ownershipId != id || existing.amount != amount) {
                                throw new IllegalArgumentException("payment request identity conflicts with committed payload");
                            }
                            return existing.receipt;
                        }
                        if (replayClaims.size() >= MAX_REPLAY_CLAIMS_PER_OWNER) {
                            throw new IllegalStateException("payment replay capacity reached; no claim eviction");
                        }
                    }
                    int index = -1;
                    for (int i = 0; i < vehicles.size(); i++) {
                        if (vehicles.get(i).getOwnershipId() == id) { index = i; break; }
                    }
                    if (index < 0) throw new IllegalArgumentException("unknown ownership id");
                    // Stage both state transitions before publishing either.
                    OwnedVehicle stagedVehicle = copyVehicle(vehicles.get(index));
                    stagedVehicle.getPaymentPlan().recordPayment(amount);
                    Payments stagedLedger = ledger.snapshot();
                    stagedLedger.makePayment(customer, id, stagedVehicle.getContractId().orElse(null), amount);
                    List<PaymentTransaction> entries = stagedLedger.getTransactions();
                    PaymentTransaction result = entries.get(entries.size() - 1);
                    // All normal validation and allocation complete before publishing the state.
                    // Under this monitor no observer can see a claim without its associated posting.
                    if (requestId != null) replayClaims.put(requestId, new ReplayClaim(id, amount, result));
                    vehicles.set(index, stagedVehicle);
                    ledger = stagedLedger;
                    return result;
            }
        }
    }
}
