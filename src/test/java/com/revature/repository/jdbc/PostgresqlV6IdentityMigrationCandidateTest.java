package com.revature.repository.jdbc;

import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import com.revature.cardealer.AccountRole;
import com.revature.cardealer.User;
import com.revature.service.Permission;
import com.revature.service.RoleAuthorizationService;
import com.revature.support.TestAccounts;

/**
 * IAM-03: explicit, transaction-owned PostgreSQL16 v5->v6 REVIEW candidate.
 * Never executes against production or during normal JdbcDatabase startup.
 * Test PASS is not independently accepted schema or external finance proof.
 */
@Tag("POSTGRESQL")
@Tag("SECURITY")
class PostgresqlV6IdentityMigrationCandidateTest {
    private static final String SCRIPT =
            "docs/audit/iam03/PG16_V6_ACCOUNT_ID_MIGRATION_CANDIDATE.sql";
    private JdbcDatabase owner;
    private JdbcDatabase candidate;
    private String schema;

    @BeforeEach
    void disposableSchemaWithPopulatedV5FinancialHistory() throws Exception {
        String url = System.getenv("DEALERSHIP_PG_TEST_URL");
        String user = System.getenv("DEALERSHIP_PG_TEST_USER");
        String password = System.getenv("DEALERSHIP_PG_TEST_PASSWORD");
        Assumptions.assumeTrue("true".equals(System.getenv("CI"))
                && "true".equals(System.getenv("W34_DISPOSABLE_ONLY"))
                && "jdbc:postgresql://localhost:5432/dealership_ci".equals(url)
                && "dealership_ci_owner".equals(user)
                && "ci-only-postgres-fixture".equals(password),
                "Only approved disposable PostgreSQL16 fixture is eligible");
        owner = new JdbcDatabase(url, user, password);
        schema = "iam03_" + UUID.randomUUID().toString().replace("-", "");
        try (Connection c = owner.openConnection(); Statement s = c.createStatement()) {
            assertEquals("16", scalar(c, "SELECT (current_setting('server_version_num')::int/10000)::text"));
            s.execute("CREATE SCHEMA " + schema);
        }
        candidate = new JdbcDatabase(url + "?currentSchema=" + schema, user, password);
        candidate.migrate();
        assertEquals(5, candidate.schemaVersion());

        JdbcUserAccountRepository writer = new JdbcUserAccountRepository(candidate);
        TestAccounts.seed(writer, AccountRole.CUSTOMER, "alice", "SyntheticAlicePass123!");
        TestAccounts.seed(writer, AccountRole.CUSTOMER, "bob", "SyntheticBobPass123!");
        TestAccounts.seed(writer, AccountRole.CUSTOMER, "spare", "SyntheticSparePass123!");

        try (Connection c = candidate.openConnection(); Statement s = c.createStatement()) {
            assertEquals(schema, scalar(c, "SELECT current_schema()"));
            s.execute("INSERT INTO inventory_listings("
                    + "listing_id,make,model,vehicle_year,price,stock_quantity,active)"
                    + " VALUES(1,'Fixture','Car',2020,1200,2,true)");
            s.execute("INSERT INTO purchase_requests(request_id,listing_id,customer_name,status)"
                    + " VALUES(1,1,'alice','PENDING')");
            s.execute("INSERT INTO owned_vehicles(ownership_id,owner_username,make,model,vehicle_year)"
                    + " VALUES(1,'alice','Fixture','Car',2020),"
                    + "(2,'bob','Fixture','Car',2020)");
            s.execute("INSERT INTO payment_plans(ownership_id,purchase_price,payment_months,"
                    + "monthly_payment,amount_paid,balance)"
                    + " VALUES(1,1200,12,100,100,1100),(2,900,9,100,0,900)");
            s.execute("INSERT INTO payment_transactions(transaction_id,customer_name,"
                    + "ownership_id,amount,cumulative_paid,resulting_balance,recorded_at)"
                    + " VALUES('PAY-000001','alice',1,100,100,1100,CURRENT_TIMESTAMP)");
        }
    }

    @AfterEach
    void dropOnlyOwnedDisposableSchema() throws Exception {
        if (owner != null && schema != null) {
            try (Connection c = owner.openConnection(); Statement s = c.createStatement()) {
                s.execute("DROP SCHEMA IF EXISTS " + schema + " CASCADE");
            }
        }
    }

    private static String scalar(Connection c, String sql) throws SQLException {
        try (Statement s = c.createStatement();
             java.sql.ResultSet r = s.executeQuery(sql)) {
            if (!r.next()) throw new AssertionError("missing scalar result");
            return r.getString(1);
        }
    }

    private String read(String sql) throws SQLException {
        try (Connection c = candidate.openConnection()) { return scalar(c, sql); }
    }

    private void execute(String sql) throws SQLException {
        try (Connection c = candidate.openConnection(); Statement s = c.createStatement()) {
            s.execute(sql);
        }
    }

    private void migrateCandidateInSingleTransaction() throws Exception {
        try (Connection c = candidate.openConnection()) {
            assertEquals(schema, scalar(c, "SELECT current_schema()"));
            assertEquals("5", scalar(c, "SELECT MAX(version)::text FROM schema_history"));
            c.setAutoCommit(false);
            try (Statement s = c.createStatement()) {
                s.execute(Files.readString(Path.of(SCRIPT)));
                c.commit();
            } catch (SQLException | RuntimeException failure) {
                c.rollback();
                throw failure;
            }
        }
        assertEquals(6, candidate.schemaVersion());
    }

    private void assertMigrationFailureAndFullRollback(String sqlstate) throws Exception {
        SQLException failure = assertThrows(SQLException.class, this::migrateCandidateInSingleTransaction);
        assertEquals(sqlstate, failure.getSQLState());
        assertEquals(5, candidate.schemaVersion(), "schema_history may not advance");
        assertEquals("0", read("SELECT count(*)::text FROM information_schema.columns "
                + "WHERE table_schema=current_schema() AND table_name='accounts' "
                + "AND column_name='account_id'"), "partial v6 schema may not survive");
        assertEquals("1100", read("SELECT balance::text FROM payment_plans WHERE ownership_id=1"));
        assertEquals("2", read("SELECT count(*)::text FROM owned_vehicles"));
        assertEquals("1", read("SELECT count(*)::text FROM payment_transactions"));
    }

    private void reject(String sqlstate, String sql) throws Exception {
        try (Connection c = candidate.openConnection(); Statement s = c.createStatement()) {
            assertEquals(sqlstate, assertThrows(SQLException.class, () -> s.execute(sql)).getSQLState());
        }
    }

    private static User credentials(String name, String secret) {
        User user = new User();
        user.setUsername(name);
        user.setPassword(secret);
        return user;
    }

    @Test
    void populatedMigrationBindsAllHistoricalAccountOwnershipAndPaymentReferences() throws Exception {
        String beforePlan = read("SELECT amount_paid::text||':'||balance::text FROM payment_plans WHERE ownership_id=1");
        String beforeReceipt = read("SELECT amount::text||':'||resulting_balance::text FROM payment_transactions WHERE transaction_id='PAY-000001'");
        migrateCandidateInSingleTransaction();

        String alice = read("SELECT account_id::text FROM accounts WHERE username='alice'");
        String bob = read("SELECT account_id::text FROM accounts WHERE username='bob'");
        assertNotNull(UUID.fromString(alice));
        assertNotEquals(alice, bob);
        assertEquals(alice, read("SELECT customer_account_id::text FROM purchase_requests WHERE request_id=1"));
        assertEquals(alice, read("SELECT owner_account_id::text FROM owned_vehicles WHERE ownership_id=1"));
        assertEquals(bob, read("SELECT owner_account_id::text FROM owned_vehicles WHERE ownership_id=2"));
        assertEquals(alice, read("SELECT customer_account_id::text FROM payment_transactions WHERE transaction_id='PAY-000001'"));
        assertEquals(beforePlan, read("SELECT amount_paid::text||':'||balance::text FROM payment_plans WHERE ownership_id=1"));
        assertEquals(beforeReceipt, read("SELECT amount::text||':'||resulting_balance::text FROM payment_transactions WHERE transaction_id='PAY-000001'"));
        assertEquals("2", read("SELECT count(*)::text FROM owned_vehicles"));
        assertEquals("1", read("SELECT count(*)::text FROM payment_transactions"));
        assertEquals("6", read("SELECT MAX(version)::text FROM schema_history"));
    }

    @Test
    void strictV6JdbcReaderMapsNonNullIdentityAndAuthenticatesRealStoredAccount() throws Exception {
        assertThrows(SecurityException.class, () -> new JdbcV6IdentityReadOnlyRepository(candidate),
                "v5 repository may not be silently treated as v6");
        migrateCandidateInSingleTransaction();
        JdbcV6IdentityReadOnlyRepository reader = new JdbcV6IdentityReadOnlyRepository(candidate);
        User account = reader.findByUsername("alice").orElseThrow(AssertionError::new);
        assertEquals(read("SELECT account_id::text FROM accounts WHERE username='alice'"), account.getAccountId());
        assertNotNull(UUID.fromString(account.getAccountId()));
        assertNotNull(UUID.fromString(account.getSessionRevision()));
        assertEquals(AccountRole.CUSTOMER, account.getRole());
        RoleAuthorizationService auth = new RoleAuthorizationService();
        auth.requireVerifiedSessions(() -> reader);
        auth.establishVerifiedSession(account, credentials("alice", "SyntheticAlicePass123!"));
        assertTrue(auth.isAuthorized(account, Permission.VIEW_OWN_PAYMENTS));
        assertFalse(auth.isAuthorized(account, Permission.MANAGE_USERS));
        assertThrows(IllegalStateException.class, () -> new JdbcUserAccountRepository(candidate),
                "old v5 mapper must not silently run against v6");
    }

    @Test
    void missingAndForgedAccountIdsCannotEstablishOrMaintainVerifiedV6Session() throws Exception {
        migrateCandidateInSingleTransaction();
        JdbcV6IdentityReadOnlyRepository reader = new JdbcV6IdentityReadOnlyRepository(candidate);
        User valid = reader.findByUsername("alice").orElseThrow(AssertionError::new);
        RoleAuthorizationService auth = new RoleAuthorizationService();
        auth.requireVerifiedSessions(() -> reader);
        User missing = reader.findByUsername("alice").orElseThrow(AssertionError::new);
        missing.setAccountId(null);
        assertThrows(SecurityException.class,
                () -> auth.establishVerifiedSession(missing, credentials("alice","SyntheticAlicePass123!")));
        User forged = reader.findByUsername("alice").orElseThrow(AssertionError::new);
        forged.setAccountId(UUID.randomUUID().toString());
        assertThrows(SecurityException.class,
                () -> auth.establishVerifiedSession(forged, credentials("alice","SyntheticAlicePass123!")));
        auth.establishVerifiedSession(valid, credentials("alice","SyntheticAlicePass123!"));
        assertTrue(auth.isAuthorized(valid, Permission.VIEW_OWN_PAYMENTS));
        valid.setAccountId(null);
        assertFalse(auth.isAuthorized(valid, Permission.VIEW_OWN_PAYMENTS));
        valid.setAccountId(reader.findByUsername("alice").orElseThrow(AssertionError::new).getAccountId());
        assertFalse(auth.isAuthorized(valid, Permission.VIEW_OWN_PAYMENTS),
                "mutating back may not restore dropped verified session");
    }

    @Test
    void invalidHistoricalPaymentOwnerFailsWithNoSchemaOrFinanceChanges() throws Exception {
        execute("UPDATE payment_transactions SET customer_name='bob' WHERE transaction_id='PAY-000001'");
        assertMigrationFailureAndFullRollback("23503");
        assertEquals("bob", read("SELECT customer_name FROM payment_transactions WHERE transaction_id='PAY-000001'"));
    }

    @Test
    void missingLegacyPaymentOwnershipFailsEntireMigrationWithoutFabrication() throws Exception {
        execute("UPDATE payment_transactions SET ownership_id=NULL WHERE transaction_id='PAY-000001'");
        assertMigrationFailureAndFullRollback("23502");
        assertEquals("1", read("SELECT count(*)::text FROM payment_transactions WHERE ownership_id IS NULL"));
    }

    @Test
    void v6ConstraintsRejectCrossOwnerIdentitySwapsAndProtectReceipt() throws Exception {
        migrateCandidateInSingleTransaction();
        reject("23503", "UPDATE owned_vehicles SET owner_account_id="
                + "(SELECT account_id FROM accounts WHERE username='bob') WHERE ownership_id=1");
        reject("23503", "UPDATE payment_transactions SET customer_name='bob',customer_account_id="
                + "(SELECT account_id FROM accounts WHERE username='bob') WHERE transaction_id='PAY-000001'");
        assertEquals(read("SELECT account_id::text FROM accounts WHERE username='alice'"),
                read("SELECT owner_account_id::text FROM owned_vehicles WHERE ownership_id=1"));
        assertEquals("alice", read("SELECT customer_name FROM payment_transactions WHERE transaction_id='PAY-000001'"));
        assertEquals("1100", read("SELECT balance::text FROM payment_plans WHERE ownership_id=1"));
    }

    @Test
    void accountIdAndUsernameAreImmutableAndReferencedAccountCannotBeDeleted() throws Exception {
        migrateCandidateInSingleTransaction();
        reject("23514", "UPDATE accounts SET account_id=gen_random_uuid() WHERE username='alice'");
        reject("23514", "UPDATE accounts SET username='alice_new' WHERE username='alice'");
        reject("23503", "DELETE FROM accounts WHERE username='alice'");
        assertEquals("alice", read("SELECT username FROM accounts WHERE username='alice'"));
        assertEquals("3", read("SELECT count(*)::text FROM accounts"));
    }

    @Test
    void deleteRecreateUnreferencedUsernameReceivesFreshIdAndOldVerifiedActorDies() throws Exception {
        migrateCandidateInSingleTransaction();
        JdbcV6IdentityReadOnlyRepository reader = new JdbcV6IdentityReadOnlyRepository(candidate);
        User old = reader.findByUsername("spare").orElseThrow(AssertionError::new);
        String oldId = old.getAccountId();
        String oldRevision = old.getSessionRevision();
        RoleAuthorizationService auth = new RoleAuthorizationService();
        auth.requireVerifiedSessions(() -> reader);
        auth.establishVerifiedSession(old, credentials("spare","SyntheticSparePass123!"));
        assertTrue(auth.isAuthorized(old, Permission.VIEW_OWNED_VEHICLES));

        execute("DELETE FROM accounts WHERE username='spare'");
        assertFalse(auth.isAuthorized(old, Permission.VIEW_OWNED_VEHICLES));
        // Deliberately restore the IDENTICAL username, role and encoded hash.
        // Only a fresh immutable account ID/revision can distinguish reincarnation.
        try (Connection c = candidate.openConnection();
             PreparedStatement insert = c.prepareStatement(
                     "INSERT INTO accounts(username, encoded_credential, role) VALUES ('spare', ?, 'CUSTOMER')")) {
            insert.setString(1, old.getPassword());
            assertEquals(1, insert.executeUpdate());
        }
        User created = reader.findByUsername("spare").orElseThrow(AssertionError::new);
        assertNotEquals(oldId, created.getAccountId());
        assertNotEquals(oldRevision, created.getSessionRevision());
        assertFalse(auth.isAuthorized(old, Permission.VIEW_OWNED_VEHICLES));
        assertThrows(SecurityException.class,
                () -> auth.establishVerifiedSession(old, credentials("spare","SyntheticSparePass123!")));
        auth.establishVerifiedSession(created, credentials("spare","SyntheticAlicePass123!"));
        assertTrue(auth.isAuthorized(created, Permission.VIEW_OWNED_VEHICLES));
    }

    @Test
    void v6ReaderCannotModifyOrEnumerateAccountsOrRunMigration() throws Exception {
        migrateCandidateInSingleTransaction();
        JdbcV6IdentityReadOnlyRepository reader = new JdbcV6IdentityReadOnlyRepository(candidate);
        User alice = reader.findByUsername("alice").orElseThrow(AssertionError::new);
        assertThrows(SecurityException.class, () -> reader.save(alice));
        assertThrows(SecurityException.class, () -> reader.updateCredentialIfCurrent("alice","old","new"));
        assertThrows(SecurityException.class, () -> reader.updateRoleIfCurrent("alice",AccountRole.CUSTOMER,AccountRole.ADMINISTRATOR));
        assertThrows(SecurityException.class, () -> reader.removeByUsername("alice"));
        assertThrows(SecurityException.class, reader::findAll);
        assertEquals("3", read("SELECT count(*)::text FROM accounts"));
        assertThrows(IllegalStateException.class, candidate::migrate,
                "normal runtime migration may not silently claim v6 is supported");
        assertEquals("6", candidate.schemaVersion());
    }
}
