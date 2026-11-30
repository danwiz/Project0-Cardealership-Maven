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
