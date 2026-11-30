package com.revature.application;

import java.util.Objects;
import java.util.function.Function;
import java.util.function.Supplier;

import com.revature.cardealer.DealershipApplicationContext;
import com.revature.repository.InventoryRepository;
import com.revature.repository.OwnershipRepository;
import com.revature.repository.PaymentTransactionRepository;
import com.revature.service.UserAccountRepository;

/** Complete configured runtime boundary, including compatibility context and repository ports. */
public final class ConfiguredDealershipApplication {
    private final InfrastructureConfiguration configuration;
    private final DealershipApplicationContext context;
    private final InventoryRepository inventory;
    private final UserAccountRepository accountMonitor;
    private final Function<String, OwnershipRepository> ownershipRepositories;
    private final Function<String, PaymentTransactionRepository> paymentRepositories;
    private final Function<String, PaymentProcessor> paymentProcessors;
    private final ApplicationPorts.PurchaseApproval purchaseApproval;

    ConfiguredDealershipApplication(InfrastructureConfiguration configuration,
            DealershipApplicationContext context, UserAccountRepository accounts,
            InventoryRepository inventory,
            Function<String, OwnershipRepository> ownershipRepositories,
            Function<String, PaymentTransactionRepository> paymentRepositories,
            Function<String, PaymentProcessor> paymentProcessors,
            ApplicationPorts.PurchaseApproval purchaseApproval) {
        this.configuration = Objects.requireNonNull(configuration, "configuration");
        this.context = Objects.requireNonNull(context, "context");
        this.accountMonitor = Objects.requireNonNull(accounts, "accounts");
        this.inventory = Objects.requireNonNull(inventory, "inventory");
        this.ownershipRepositories = Objects.requireNonNull(ownershipRepositories, "ownershipRepositories");
        this.paymentRepositories = Objects.requireNonNull(paymentRepositories, "paymentRepositories");
        this.paymentProcessors = Objects.requireNonNull(paymentProcessors, "paymentProcessors");
        this.purchaseApproval = purchaseApproval;
        if (configuration.getMode() == InfrastructureConfiguration.Mode.JDBC
                && purchaseApproval == null) {
            throw new IllegalStateException("JDBC purchase approval must be atomic");
        }
    }

    /** In-memory authorization and state access share the authoritative account monitor.
     * JDBC retains its existing database transaction boundary.
     */
    <T> T withIdentityBoundary(Supplier<T> operation) {
        if (configuration.getMode() == InfrastructureConfiguration.Mode.IN_MEMORY) {
            synchronized (accountMonitor) { return operation.get(); }
        }
        return operation.get();
    }

    public InfrastructureConfiguration getConfiguration() { return configuration; }
    public DealershipApplicationContext getContext() { return context; }
    /** Public read-only account view; use authenticated services for modifications. */
    public UserAccountRepository getAccounts() { return context.getAccountRepository(); }
    public InventoryRepository getInventory() { return inventory; }
    public ApplicationPorts.PurchaseApproval getPurchaseApproval() { return purchaseApproval; }
    public OwnershipRepository ownershipFor(String customerName) {
        return ownershipRepositories.apply(customerName);
    }
    public PaymentTransactionRepository paymentsFor(String customerName) {
        return paymentRepositories.apply(customerName);
    }
    public PaymentProcessor paymentProcessorFor(String customerName) {
        return paymentProcessors.apply(customerName);
    }
}
