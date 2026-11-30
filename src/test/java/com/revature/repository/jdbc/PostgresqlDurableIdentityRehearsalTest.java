package com.revature.repository.jdbc;

import static org.junit.jupiter.api.Assertions.*;
import java.sql.*;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import org.junit.jupiter.api.*;
import com.revature.cardealer.AccountRole;
import com.revature.support.TestAccounts;

/** Review-only rehearsal against isolated disposable PG16 schema v5, not a production migrator. */
@Tag("POSTGRESQL")
@Tag("SECURITY")
class PostgresqlDurableIdentityRehearsalTest {
    private JdbcDatabase base;
    private JdbcDatabase database;
    private String schema;

    @BeforeEach
    void createFixture() throws Exception {
        String url = System.getenv("DEALERSHIP_PG_TEST_URL");
        String user = System.getenv("DEALERSHIP_PG_TEST_USER");
        String password = System.getenv("DEALERSHIP_PG_TEST_PASSWORD");
        Assumptions.assumeTrue("true".equals(System.getenv("CI"))
                && "true".equals(System.getenv("W34_DISPOSABLE_ONLY"))
                && "jdbc:postgresql://localhost:5432/dealership_ci".equals(url)
                && "dealership_ci_owner".equals(user) && "ci-only-postgres-fixture".equals(password));
        base = new JdbcDatabase(url, user, password);
        schema = "m02075_" + UUID.randomUUID().toString().replace("-", "");
        try (Connection c = base.openConnection(); Statement s = c.createStatement()) {
            assertEquals("16", scalar(c, "SELECT (current_setting('server_version_num')::int/10000)::text"));
            s.execute("CREATE SCHEMA " + schema);
        }
        database = new JdbcDatabase(url + "?currentSchema=" + schema, user, password);
        database.migrate();
        assertEquals(5, database.schemaVersion());
        var accounts = new JdbcUserAccountRepository(database);
        TestAccounts.seed(accounts, AccountRole.CUSTOMER, "alice", "SyntheticPass1!");
        TestAccounts.seed(accounts, AccountRole.CUSTOMER, "bob", "SyntheticPass2!");
        try (Connection c = database.openConnection(); Statement s = c.createStatement()) {
            s.execute("INSERT INTO inventory_listings(listing_id,make,model,vehicle_year,price,stock_quantity,active) VALUES(1,'Fixture','Car',2020,1200,1,true)");
            s.execute("INSERT INTO purchase_requests(request_id,listing_id,customer_name,status) VALUES(1,1,'alice','PENDING')");
            s.execute("INSERT INTO owned_vehicles(ownership_id,owner_username,make,model,vehicle_year) VALUES(1,'alice','Fixture','Car',2020),(2,'bob','Fixture','Car',2020)");
            s.execute("INSERT INTO payment_plans(ownership_id,purchase_price,payment_months,monthly_payment,amount_paid,balance) VALUES(1,1200,12,100,100,1100),(2,900,9,100,0,900)");
            s.execute("INSERT INTO payment_transactions(transaction_id,customer_name,ownership_id,amount,cumulative_paid,resulting_balance,recorded_at) VALUES('PAY-000001','alice',1,100,100,1100,CURRENT_TIMESTAMP)");
        }
    }
    @AfterEach
    void cleanup() throws Exception {
        if (base != null && schema != null) {
            try (Connection c = base.openConnection(); Statement s = c.createStatement()) { s.execute("DROP SCHEMA IF EXISTS " + schema + " CASCADE"); }
        }
    }
    private void rehearse() throws Exception {
        try (Connection c = database.openConnection(); Statement s = c.createStatement()) {
            assertEquals(schema, scalar(c, "SELECT current_schema()"));
            c.setAutoCommit(false);
            try {
                s.execute(Files.readString(Path.of("docs/audit/m02075/DISPOSABLE_IDENTITY_REPLAY_REHEARSAL.sql")));
                c.commit();
            } catch (SQLException failure) { c.rollback(); throw failure; }
        }
    }
    private static String scalar(Connection c, String sql) throws SQLException {
        try (Statement s = c.createStatement(); ResultSet r = s.executeQuery(sql)) {
            if (!r.next()) throw new SQLException("no result");
            return r.getString(1);
        }
    }
    private void rejected(String state, String sql) throws Exception {
        try (Connection c = database.openConnection(); Statement s = c.createStatement()) {
            assertEquals(state, assertThrows(SQLException.class, () -> s.execute(sql)).getSQLState());
        }
    }

    @Test
    void populatedMigrationPreservesReferencesAndSessionIndependence() throws Exception {
        rehearse();
        try (Connection c = database.openConnection(); Statement s = c.createStatement()) {
            String id = scalar(c, "SELECT account_id::text FROM accounts WHERE username='alice'");
            String revision = scalar(c, "SELECT session_revision::text FROM accounts WHERE username='alice'");
            assertEquals(id, scalar(c, "SELECT customer_account_id::text FROM purchase_requests WHERE request_id=1"));
            assertEquals(id, scalar(c, "SELECT owner_account_id::text FROM owned_vehicles WHERE ownership_id=1"));
            assertEquals(id, scalar(c, "SELECT customer_account_id::text FROM payment_transactions WHERE transaction_id='PAY-000001'"));
            assertNotEquals(id, scalar(c, "SELECT account_id::text FROM accounts WHERE username='bob'"));
            s.execute("UPDATE accounts SET encoded_credential='synthetic-rotated-value' WHERE username='alice'");
            assertEquals(id, scalar(c, "SELECT account_id::text FROM accounts WHERE username='alice'"));
            assertNotEquals(revision, scalar(c, "SELECT session_revision::text FROM accounts WHERE username='alice'"));
            assertEquals("1100", scalar(c, "SELECT balance::text FROM payment_plans WHERE ownership_id=1"));
        }
        assertEquals(5, database.schemaVersion(), "review fixture must not advertise production v6");
    }
    @Test
    void rejectsIdentityMutationDeletionAndCrossOwnerReferences() throws Exception {
        rehearse();
        rejected("23514", "UPDATE accounts SET account_id=gen_random_uuid() WHERE username='alice'");
        rejected("23503", "DELETE FROM accounts WHERE username='alice'");
        rejected("23503", "UPDATE owned_vehicles SET owner_account_id=(SELECT account_id FROM accounts WHERE username='bob') WHERE ownership_id=1");
        rejected("23503", "UPDATE payment_transactions SET customer_name='bob',customer_account_id=(SELECT account_id FROM accounts WHERE username='bob') WHERE transaction_id='PAY-000001'");
    }
    @Test
    void inconsistentLegacyAttributionFailsAndRollsBackMigration() throws Exception {
        try (Connection c = database.openConnection(); Statement s = c.createStatement()) {
            s.execute("UPDATE payment_transactions SET customer_name='bob' WHERE transaction_id='PAY-000001'");
        }
        assertEquals("23503", assertThrows(SQLException.class, this::rehearse).getSQLState());
        try (Connection c = database.openConnection()) {
            assertEquals("0", scalar(c, "SELECT count(*)::text FROM information_schema.columns WHERE table_schema=current_schema() AND table_name='accounts' AND column_name='account_id'"));
            assertEquals("bob", scalar(c, "SELECT customer_name FROM payment_transactions WHERE transaction_id='PAY-000001'"));
        }
    }
    @Test
    void deferredReceiptConstraintRejectsOrphanClaimAndRollsBackPlan() throws Exception {
        rehearse();
        try (Connection c = database.openConnection(); Statement s = c.createStatement()) {
            c.setAutoCommit(false);
            s.execute("INSERT INTO m02075_payment_claims SELECT account_id,'fixture-orphan',1,100,'PAY-orphan' FROM accounts WHERE username='alice'");
            s.execute("UPDATE payment_plans SET amount_paid=200,balance=1000 WHERE ownership_id=1");
            assertEquals("23503", assertThrows(SQLException.class, c::commit).getSQLState());
            c.rollback();
        }
        try (Connection c = database.openConnection()) {
            assertEquals("0", scalar(c, "SELECT count(*)::text FROM m02075_payment_claims"));
            assertEquals("1100", scalar(c, "SELECT balance::text FROM payment_plans WHERE ownership_id=1"));
        }
    }
    @Test
    void committedClaimSurvivesReconnectAndRejectsDuplicateOrMismatchedReceipt() throws Exception {
        rehearse();
        try (Connection c = database.openConnection(); Statement s = c.createStatement()) {
            c.setAutoCommit(false);
            s.execute("INSERT INTO m02075_payment_claims SELECT account_id,'fixture-once',1,100,'PAY-fixture-new' FROM accounts WHERE username='alice'");
            s.execute("UPDATE payment_plans SET amount_paid=200,balance=1000 WHERE ownership_id=1");
            s.execute("INSERT INTO payment_transactions(transaction_id,customer_name,customer_account_id,ownership_id,amount,cumulative_paid,resulting_balance,recorded_at) SELECT 'PAY-fixture-new',username,account_id,1,100,200,1000,CURRENT_TIMESTAMP FROM accounts WHERE username='alice'");
            c.commit();
        }
        rejected("23505", "INSERT INTO m02075_payment_claims SELECT account_id,'fixture-once',1,100,'PAY-fixture-other' FROM accounts WHERE username='alice'");
        rejected("23503", "INSERT INTO m02075_payment_claims SELECT account_id,'fixture-mismatch',1,101,'PAY-000001' FROM accounts WHERE username='alice'");
        try (Connection c = database.openConnection()) {
            assertEquals("PAY-fixture-new", scalar(c, "SELECT transaction_id FROM m02075_payment_claims WHERE request_id='fixture-once'"));
            assertEquals("1000", scalar(c, "SELECT balance::text FROM payment_plans WHERE ownership_id=1"));
            assertEquals("2", scalar(c, "SELECT count(*)::text FROM payment_transactions"));
        }
    }
}
