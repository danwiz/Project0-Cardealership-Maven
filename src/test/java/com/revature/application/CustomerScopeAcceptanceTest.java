package com.revature.application;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Tag;
import com.revature.cardealer.AccountRole;
import com.revature.cardealer.Car;
import com.revature.cardealer.User;
import com.revature.support.AuthenticatedAccounts;

/** Synthetic two-customer acceptance contract; no external systems or real accounts. */
@Tag("SECURITY")
class CustomerScopeAcceptanceTest {
    private ConfiguredDealershipApplication app;
    private DealershipQueryService queries;
    private User alice;
    private User bob;
    private long ownershipId;

    @BeforeEach
    void setup() {
        app = DealershipCompositionRoot.create(InfrastructureConfiguration.inMemory());
        app.getContext().getCustomerLoginService().registerUser("fixture-alice", "SyntheticPassword1!");
        app.getContext().getCustomerLoginService().registerUser("fixture-bob", "SyntheticPassword2!");
        alice = AuthenticatedAccounts.login(app, AccountRole.CUSTOMER, "fixture-alice", "SyntheticPassword1!");
        bob = AuthenticatedAccounts.login(app, AccountRole.CUSTOMER, "fixture-bob", "SyntheticPassword2!");
        app.ownershipFor(alice.getUsername()).add(new Car("Fixture", "A", 2020), 1200, 12);
        ownershipId = app.ownershipFor(alice.getUsername()).findAll().get(0).getOwnershipId();
        queries = new DealershipQueryService(app);
    }

    @Test
    void ownerCanReadAndPayOwnVehicle() {
        assertEquals(1, queries.ownership(alice).size());
        new RecordPaymentCommand(app).execute(alice, alice.getUsername(), ownershipId, 100);
        assertEquals(100, queries.ownership(alice).get(0).getAmountPaid());
        assertEquals(1, queries.payments(alice).getTransactions().size());
    }

    @Test
    void otherCustomerCannotReadOwnership() {
        assertTrue(queries.ownership(bob).isEmpty(), "ISO-002: owner scope must exclude other ownership");
    }

    @Test
    void otherCustomerCannotReadPaymentReport() {
        new RecordPaymentCommand(app).execute(alice, alice.getUsername(), ownershipId, 100);
        var report = queries.payments(bob);
        assertAll("ISO-003: unrelated customer report",
                () -> assertTrue(report.getTransactions().isEmpty(), "transactions must be scoped"),
                () -> assertEquals(0, report.getBalance(), "balance must be scoped"));
    }

    @Test
    void distinctOwnersHaveDistinctIdsAndBalances() {
        app.ownershipFor(bob.getUsername()).add(new Car("Fixture", "B", 2021), 900, 9);
        long bobId = queries.ownership(bob).get(0).getOwnershipId();
        assertNotEquals(ownershipId, bobId);
        new RecordPaymentCommand(app).execute(bob, bob.getUsername(), bobId, 100);
        assertEquals(1200, queries.payments(alice).getBalance());
        assertEquals(800, queries.payments(bob).getBalance());
        assertEquals(0, queries.ownership(alice).get(0).getAmountPaid());
    }

    @Test
    void staffReportsRequireExplicitCustomerScope() {
        com.revature.support.TestAccounts.seed(com.revature.support.TestAccounts.trustedRepository(app),
                AccountRole.EMPLOYEE, "fixture-staff", "SyntheticStaffPassword!");
        User staff = AuthenticatedAccounts.login(app, AccountRole.EMPLOYEE,
                "fixture-staff", "SyntheticStaffPassword!");
        new RecordPaymentCommand(app).execute(alice, alice.getUsername(), ownershipId, 100);
        assertThrows(IllegalArgumentException.class, () -> queries.payments(staff));
        assertEquals(1100, queries.payments(staff, alice.getUsername()).getBalance());
        assertEquals(0, queries.payments(staff, bob.getUsername()).getBalance());
    }

    @Test
    void legacySnapshotCannotSilentlyOmitScopedState() {
        assertFalse(app.getContext().isLegacySnapshotEnabled());
        assertThrows(SecurityException.class, () -> app.getContext().snapshotSource());
    }

    @Test
    void recreatedUsernameCannotInheritRetiredOwnership() {
        var repository = com.revature.support.TestAccounts.trustedRepository(app);
        String originalId = alice.getAccountId();
        new RecordPaymentCommand(app).execute(alice, alice.getUsername(), ownershipId, 100);
        assertTrue(repository.removeByUsername(alice.getUsername()));
        app.getContext().getCustomerLoginService().registerUser(alice.getUsername(), "NewSyntheticPassword!");
        User replacement = AuthenticatedAccounts.login(app, AccountRole.CUSTOMER, alice.getUsername(), "NewSyntheticPassword!");
        assertNotEquals(originalId, replacement.getAccountId());
        assertTrue(queries.ownership(replacement).isEmpty());
        assertTrue(queries.payments(replacement).getTransactions().isEmpty());
        assertEquals(0, queries.payments(replacement).getBalance());
        assertThrows(SecurityException.class, () -> queries.ownership(alice));
    }

    @Test
    void credentialRotationRetainsOwnershipButRevokesOldSession() {
        var repository = com.revature.support.TestAccounts.trustedRepository(app);
        com.revature.support.TestAccounts.rotateCredential(repository, alice.getUsername(), "RotatedSyntheticPassword!");
        assertThrows(SecurityException.class, () -> queries.ownership(alice));
        User fresh = AuthenticatedAccounts.login(app, AccountRole.CUSTOMER, alice.getUsername(), "RotatedSyntheticPassword!");
        assertEquals(alice.getAccountId(), fresh.getAccountId());
        assertNotEquals(alice.getSessionRevision(), fresh.getSessionRevision());
        assertEquals(ownershipId, queries.ownership(fresh).get(0).getOwnershipId());
    }

    @Test
    void roleChangeAndRestorationPreserveIdentityNotSession() {
        var repository = com.revature.support.TestAccounts.trustedRepository(app);
        assertTrue(repository.updateRoleIfCurrent(alice.getUsername(), AccountRole.CUSTOMER, AccountRole.EMPLOYEE));
        assertThrows(SecurityException.class, () -> queries.ownership(alice));
        assertTrue(repository.updateRoleIfCurrent(alice.getUsername(), AccountRole.EMPLOYEE, AccountRole.CUSTOMER));
        User fresh = AuthenticatedAccounts.login(app, AccountRole.CUSTOMER, alice.getUsername(), "SyntheticPassword1!");
        assertEquals(alice.getAccountId(), fresh.getAccountId());
        assertEquals(ownershipId, queries.ownership(fresh).get(0).getOwnershipId());
        assertThrows(SecurityException.class, () -> queries.ownership(alice));
    }

    @Test
    void cachedAdaptersRejectRetiredOwner() {
        var ownership = app.ownershipFor(alice.getUsername());
        var payments = app.paymentsFor(alice.getUsername());
        var processor = app.paymentProcessorFor(alice.getUsername());
        var repository = com.revature.support.TestAccounts.trustedRepository(app);
        assertTrue(repository.removeByUsername(alice.getUsername()));
        app.getContext().getCustomerLoginService().registerUser(alice.getUsername(), "ReplacementSyntheticPassword!");
        assertThrows(SecurityException.class, ownership::findAll);
        assertThrows(SecurityException.class, payments::findAll);
        assertThrows(SecurityException.class, () -> processor.record(alice.getUsername(), ownershipId, 100));
    }

    @Test
    void retiredBuyerPendingRequestCannotBeApprovedForRecreatedUsername() {
        var accounts = com.revature.support.TestAccounts.trustedRepository(app);
        com.revature.support.TestAccounts.seed(accounts, AccountRole.EMPLOYEE, "fixture-reviewer", "SyntheticStaffPassword!");
        User staff = AuthenticatedAccounts.login(app, AccountRole.EMPLOYEE, "fixture-reviewer", "SyntheticStaffPassword!");
        app.getInventory().addListing("Fixture", "Pending", 2023, 1800, 1);
        ConfiguredDomainAdapter domain = new ConfiguredDomainAdapter(app);
        new RequestPurchaseCommand(domain, domain).execute(alice, 0);
        assertTrue(accounts.removeByUsername(alice.getUsername()));
        app.getContext().getCustomerLoginService().registerUser(alice.getUsername(), "ReplacementSyntheticPassword!");
        User replacement = AuthenticatedAccounts.login(app, AccountRole.CUSTOMER, alice.getUsername(), "ReplacementSyntheticPassword!");
        ReviewPurchaseRequestCommand review = new ReviewPurchaseRequestCommand(domain, domain, domain, app.getPurchaseApproval());
        assertThrows(SecurityException.class, () -> review.approve(staff, 0, 12, false),
                "LC-07: retired request must not create ownership for a replacement identity");
        assertTrue(app.getInventory().purchaseRequests().get(0).isPending());
        assertEquals(1, app.getInventory().listings().get(0).getStockQuantity());
        assertTrue(queries.ownership(replacement).isEmpty());
    }

    @Test
    void activeBuyerRequestCreatesMatchingContractAndOwnership() {
        var accounts = com.revature.support.TestAccounts.trustedRepository(app);
        com.revature.support.TestAccounts.seed(accounts, AccountRole.EMPLOYEE, "fixture-reviewer", "SyntheticStaffPassword!");
        User staff = AuthenticatedAccounts.login(app, AccountRole.EMPLOYEE, "fixture-reviewer", "SyntheticStaffPassword!");
        app.getInventory().addListing("Fixture", "Pending", 2023, 1800, 1);
        ConfiguredDomainAdapter domain = new ConfiguredDomainAdapter(app);
        new RequestPurchaseCommand(domain, domain).execute(alice, 0);
        ReviewPurchaseRequestCommand review = new ReviewPurchaseRequestCommand(domain, domain, domain, app.getPurchaseApproval());
        assertEquals(1800, review.approve(staff, 0, 12, false));
        assertEquals(0, app.getInventory().listings().get(0).getStockQuantity());
        var accepted = app.getInventory().purchaseRequests().get(0);
        assertEquals(com.revature.cardealer.PurchaseRequestStatus.ACCEPTED, accepted.getStatus());
        assertTrue(app.ownershipFor(alice.getUsername()).findAll().stream().anyMatch(v ->
                v.getContractId().equals(accepted.getContractId())));
    }

    @Test
    void unboundLegacyRequestCannotBeApprovedInScopedRuntime() {
        var accounts = com.revature.support.TestAccounts.trustedRepository(app);
        com.revature.support.TestAccounts.seed(accounts, AccountRole.EMPLOYEE, "fixture-reviewer", "SyntheticStaffPassword!");
        User staff = AuthenticatedAccounts.login(app, AccountRole.EMPLOYEE, "fixture-reviewer", "SyntheticStaffPassword!");
        app.getInventory().addListing("Fixture", "Legacy", 2023, 1800, 1);
        app.getContext().getInventory().setpOffer(alice.getUsername(), 0);
        ConfiguredDomainAdapter domain = new ConfiguredDomainAdapter(app);
        assertThrows(SecurityException.class, () -> new ReviewPurchaseRequestCommand(domain, domain, domain)
                .approve(staff, 0, 12, false));
        assertTrue(app.getInventory().purchaseRequests().get(0).isPending());
        assertEquals(1, app.getInventory().listings().get(0).getStockQuantity());
    }

    @Test
    void ownershipOverflowDoesNotConsumePendingRequestOrStock() {
        var accounts = com.revature.support.TestAccounts.trustedRepository(app);
        com.revature.support.TestAccounts.seed(accounts, AccountRole.EMPLOYEE, "fixture-reviewer", "SyntheticStaffPassword!");
        User staff = AuthenticatedAccounts.login(app, AccountRole.EMPLOYEE, "fixture-reviewer", "SyntheticStaffPassword!");
        app.getInventory().addListing("Fixture", "Overflow", 2023, Integer.MAX_VALUE, 1);
        ConfiguredDomainAdapter domain = new ConfiguredDomainAdapter(app);
        new RequestPurchaseCommand(domain, domain).execute(alice, 0);
        assertThrows(ArithmeticException.class, () -> new ReviewPurchaseRequestCommand(domain, domain, domain)
                .approve(staff, 0, 12, false));
        assertTrue(app.getInventory().purchaseRequests().get(0).isPending());
        assertEquals(1, app.getInventory().listings().get(0).getStockQuantity());
        assertEquals(1, queries.ownership(alice).size());
        assertEquals(1200, queries.payments(alice).getBalance());
    }

    @Test
    void replacementCannotReadRetiredAcquisitionContract() {
        var accounts = com.revature.support.TestAccounts.trustedRepository(app);
        com.revature.support.TestAccounts.seed(accounts, AccountRole.EMPLOYEE, "fixture-reviewer", "SyntheticStaffPassword!");
        User staff = AuthenticatedAccounts.login(app, AccountRole.EMPLOYEE, "fixture-reviewer", "SyntheticStaffPassword!");
        app.getInventory().addListing("Fixture", "Contract", 2023, 1800, 1);
        ConfiguredDomainAdapter domain = new ConfiguredDomainAdapter(app);
        new RequestPurchaseCommand(domain, domain).execute(alice, 0);
        new ReviewPurchaseRequestCommand(domain, domain, domain).approve(staff, 0, 12, false);
        assertEquals(alice.getUsername(), new AcquisitionLifecycleQueryService(app).find(alice, "ACQ-000000").getCustomerName());
        assertTrue(accounts.removeByUsername(alice.getUsername()));
        app.getContext().getCustomerLoginService().registerUser(alice.getUsername(), "ReplacementSyntheticPassword!");
        User replacement = AuthenticatedAccounts.login(app, AccountRole.CUSTOMER, alice.getUsername(), "ReplacementSyntheticPassword!");
        assertThrows(SecurityException.class, () -> new AcquisitionLifecycleQueryService(app).find(replacement, "ACQ-000000"));
    }

    @Test
    void transactionIdsAreUniqueAcrossCustomerScopes() {
        app.ownershipFor(bob.getUsername()).add(new Car("Fixture", "B", 2021), 900, 9);
        long bobId = queries.ownership(bob).get(0).getOwnershipId();
        var command = new RecordPaymentCommand(app);
        var first = command.execute(alice, alice.getUsername(), ownershipId, 100);
        var second = command.execute(bob, bob.getUsername(), bobId, 100);
        assertNotEquals(first.getTransactionId(), second.getTransactionId());
        assertEquals(first.getTransactionId(), queries.payments(alice).getTransactions().get(0).getTransactionId());
    }

    @Test
    void ownershipReadCannotMutateAuthoritativePlanOrCar() {
        var exposed = app.ownershipFor(alice.getUsername()).findById(ownershipId).orElseThrow();
        exposed.getPaymentPlan().recordPayment(100);
        exposed.getVehicle().setCarMake("Changed detached value");
        var current = queries.ownership(alice).get(0);
        assertAll(() -> assertEquals(0, current.getAmountPaid()),
                () -> assertEquals("Fixture", current.getMake()),
                () -> assertEquals(1200, queries.payments(alice).getBalance()));
    }

    @Test
    void ledgerReadCannotCreateAuthoritativePayment() {
        var exposed = app.paymentsFor(alice.getUsername()).ledger();
        exposed.makePayment(alice.getUsername(), ownershipId, 100);
        assertTrue(queries.payments(alice).getTransactions().isEmpty());
        assertEquals(1200, queries.payments(alice).getBalance());
        assertEquals(0, queries.ownership(alice).get(0).getAmountPaid());
    }

    @Test
    void competingPaymentsCannotOverpayOrSplitLedgerAndPlan() throws Exception {
        var pool = java.util.concurrent.Executors.newFixedThreadPool(2);
        var ready = new java.util.concurrent.CountDownLatch(2);
        var go = new java.util.concurrent.CountDownLatch(1);
        java.util.concurrent.Callable<Boolean> contender = () -> {
            ready.countDown();
            if (!go.await(5, java.util.concurrent.TimeUnit.SECONDS)) throw new AssertionError("start timeout");
            try {
                new RecordPaymentCommand(app).execute(alice, alice.getUsername(), ownershipId, 700);
                return true;
            } catch (IllegalArgumentException expected) { return false; }
        };
        try {
            var first = pool.submit(contender);
            var second = pool.submit(contender);
            assertTrue(ready.await(5, java.util.concurrent.TimeUnit.SECONDS));
            go.countDown();
            assertNotEquals(first.get(10, java.util.concurrent.TimeUnit.SECONDS),
                    second.get(10, java.util.concurrent.TimeUnit.SECONDS));
            assertEquals(700, queries.ownership(alice).get(0).getAmountPaid());
            assertEquals(700, queries.payments(alice).getTotalPaid());
            assertEquals(500, queries.payments(alice).getBalance());
            assertEquals(1, queries.payments(alice).getTransactions().size());
        } finally {
            go.countDown();
            pool.shutdownNow();
        }
    }

    @Test
    void inputCarMutationCannotChangeStoredOwnership() {
        Car input = new Car("Original", "Fixture", 2020);
        app.ownershipFor(bob.getUsername()).add(input, 900, 9);
        input.setCarMake("Changed");
        assertEquals("Original", queries.ownership(bob).get(0).getMake());
    }

    @Test
    void deniedPaymentLeavesBothLedgerAndPlanUnchanged() {
        var command = new RecordPaymentCommand(app);
        command.execute(alice, alice.getUsername(), ownershipId, 100);
        assertThrows(IllegalArgumentException.class,
                () -> command.execute(alice, alice.getUsername(), ownershipId, 1101));
        assertEquals(100, queries.ownership(alice).get(0).getAmountPaid());
        assertEquals(100, queries.payments(alice).getTotalPaid());
        assertEquals(1100, queries.payments(alice).getBalance());
        assertEquals(1, queries.payments(alice).getTransactions().size());
    }

    @Test
    void scopedPaymentIdsRemainDistinctAcrossIndependentRuntimes() {
        var first = new RecordPaymentCommand(app).execute(alice, alice.getUsername(), ownershipId, 100);
        var secondApp = DealershipCompositionRoot.create(InfrastructureConfiguration.inMemory());
        secondApp.getContext().getCustomerLoginService().registerUser("fixture-alice", "SyntheticPassword1!");
        User secondActor = AuthenticatedAccounts.login(secondApp, AccountRole.CUSTOMER, "fixture-alice", "SyntheticPassword1!");
        secondApp.ownershipFor(secondActor.getUsername()).add(new Car("Fixture", "A", 2020), 1200, 12);
        long id = secondApp.ownershipFor(secondActor.getUsername()).findAll().get(0).getOwnershipId();
        var second = new RecordPaymentCommand(secondApp).execute(secondActor, secondActor.getUsername(), id, 100);
        assertNotEquals(first.getTransactionId(), second.getTransactionId());
    }

    @Test
    void otherCustomerCannotMutateOwnershipPayment() {
        RuntimeException denied = assertThrows(RuntimeException.class,
                () -> new RecordPaymentCommand(app).execute(bob, bob.getUsername(), ownershipId, 100),
                "ISO-004: cross-owner payment must be rejected");
        assertTrue(denied instanceof SecurityException || denied instanceof IllegalArgumentException,
                "denial must be an authorization or unknown-ownership response");
        assertEquals(0, queries.ownership(alice).get(0).getAmountPaid());
        assertTrue(queries.payments(alice).getTransactions().isEmpty());
    }
}
