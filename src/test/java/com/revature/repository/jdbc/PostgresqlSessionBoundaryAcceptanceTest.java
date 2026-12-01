package com.revature.repository.jdbc;

import static org.junit.jupiter.api.Assertions.*;

import java.sql.Connection;
import java.sql.Statement;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import com.revature.cardealer.AccountRole;
import com.revature.cardealer.User;
import com.revature.service.Pbkdf2PasswordHasher;
import com.revature.service.Permission;
import com.revature.service.RoleAuthorizationService;
import com.revature.support.TestAccounts;

/**
 * IAM-02 / IAM-03: disposable PostgreSQL16 revocation observations.
 *
 * Two independent JDBC repository objects open distinct connections against the
 * same isolated schema, but run inside one JVM. This is NOT multi-process,
 * production migration, independent AppSec, or external IAM acceptance.
 *
 * The explicit account-ID gap witness must NEVER be interpreted as a PASS for
 * durable account-incarnation enforcement. Current version-five JDBC does not
 * populate User.accountId, and IAM-03 remains an open release blocker.
 */
@Tag("POSTGRESQL")
@Tag("SECURITY")
class PostgresqlSessionBoundaryAcceptanceTest {
    private JdbcDatabase owner;
    private JdbcUserAccountRepository repositoryA;
    private JdbcUserAccountRepository repositoryB;
    private String schema;

    private static User credentials(String username, String password) {
        User input = new User();
        input.setUsername(username);
        input.setPassword(password);
        return input;
    }

    private static RoleAuthorizationService gate(JdbcUserAccountRepository repository) {
        RoleAuthorizationService policy = new RoleAuthorizationService();
        policy.requireVerifiedSessions(() -> repository);
        assertTrue(policy.enforcesVerifiedSessions());
        return policy;
    }

    private User seed(String username, String password, AccountRole role) {
        TestAccounts.seed(repositoryA, role, username, password);
        return repositoryA.findByUsername(username).orElseThrow(AssertionError::new);
    }

    @BeforeEach
    void isolatedPostgresql16Schema() throws Exception {
        String url = System.getenv("DEALERSHIP_PG_TEST_URL");
        String username = System.getenv("DEALERSHIP_PG_TEST_USER");
        String password = System.getenv("DEALERSHIP_PG_TEST_PASSWORD");
        Assumptions.assumeTrue("true".equals(System.getenv("CI"))
                && "true".equals(System.getenv("W34_DISPOSABLE_ONLY"))
                && "jdbc:postgresql://localhost:5432/dealership_ci".equals(url)
                && "dealership_ci_owner".equals(username)
                && "ci-only-postgres-fixture".equals(password),
                "requires exact dedicated disposable PG16 CI service");
        owner = new JdbcDatabase(url, username, password);
        schema = "iam02_" + UUID.randomUUID().toString().replace("-", "");
        try (Connection c = owner.openConnection(); Statement s = c.createStatement()) {
            assertEquals("16", read(c, "SELECT (current_setting('server_version_num')::int/10000)::text"));
            s.execute("CREATE SCHEMA " + schema);
        }
        String databaseUrl = url + "?currentSchema=" + schema;
        JdbcDatabase a = new JdbcDatabase(databaseUrl, username, password);
        JdbcDatabase b = new JdbcDatabase(databaseUrl, username, password);
        a.migrate();
        assertEquals(5, a.schemaVersion(), "rehearsal must not imply production schema v6");
        assertEquals(5, b.schemaVersion());
        repositoryA = new JdbcUserAccountRepository(a);
        repositoryB = new JdbcUserAccountRepository(b);
    }

    @AfterEach
    void dropIsolatedSchema() throws Exception {
        if (owner != null && schema != null) {
            try (Connection c = owner.openConnection(); Statement s = c.createStatement()) {
                s.execute("DROP SCHEMA IF EXISTS " + schema + " CASCADE");
            }
        }
    }

    private static String read(Connection connection, String query) throws Exception {
        try (Statement statement = connection.createStatement();
             java.sql.ResultSet rows = statement.executeQuery(query)) {
            if (!rows.next()) throw new AssertionError("missing query result");
            return rows.getString(1);
        }
    }

    @Test
    void credentialRotationRevokesBothPreviouslyVerifiedJdbcRepositorySessions() {
        String name = "customer_rotation";
        String oldSecret = "SyntheticOldPass123!";
        String newSecret = "SyntheticNewPass456!";
        User verifiedA = seed(name, oldSecret, AccountRole.CUSTOMER);
        User verifiedB = repositoryB.findByUsername(name).orElseThrow(AssertionError::new);
        RoleAuthorizationService a = gate(repositoryA);
        RoleAuthorizationService b = gate(repositoryB);
        a.establishVerifiedSession(verifiedA, credentials(name, oldSecret));
        b.establishVerifiedSession(verifiedB, credentials(name, oldSecret));
        assertTrue(a.isAuthorized(verifiedA, Permission.VIEW_OWN_PAYMENTS));
        assertTrue(b.isAuthorized(verifiedB, Permission.VIEW_OWN_PAYMENTS));

        String oldGeneration = verifiedA.getSessionRevision();
        assertNotNull(oldGeneration);
        assertTrue(repositoryB.updateCredentialIfCurrent(name, verifiedB.getPassword(),
                new Pbkdf2PasswordHasher().hash(newSecret)));
        User latest = repositoryA.findByUsername(name).orElseThrow(AssertionError::new);
        assertNotEquals(oldGeneration, latest.getSessionRevision(),
                "PG16 trigger must persistently advance revision");
        assertFalse(a.isAuthorized(verifiedA, Permission.VIEW_OWN_PAYMENTS));
        assertFalse(b.isAuthorized(verifiedB, Permission.VIEW_OWN_PAYMENTS));

        assertThrows(SecurityException.class,
                () -> a.establishVerifiedSession(verifiedA, credentials(name, oldSecret)));
        assertThrows(SecurityException.class,
                () -> a.establishVerifiedSession(latest, credentials(name, oldSecret)));
        a.establishVerifiedSession(latest, credentials(name, newSecret));
        assertTrue(a.isAuthorized(latest, Permission.VIEW_OWN_PAYMENTS));
    }

    @Test
    void demotionRestorationDoesNotRevivePreviouslyVerifiedEmployeeSession() {
        String name = "employee_demote";
        String password = "SyntheticStaffPass123!";
        User oldA = seed(name, password, AccountRole.EMPLOYEE);
        User oldB = repositoryB.findByUsername(name).orElseThrow(AssertionError::new);
        RoleAuthorizationService a = gate(repositoryA);
        RoleAuthorizationService b = gate(repositoryB);
        a.establishVerifiedSession(oldA, credentials(name, password));
        b.establishVerifiedSession(oldB, credentials(name, password));
        assertTrue(a.isAuthorized(oldA, Permission.MANAGE_INVENTORY));
        assertTrue(b.isAuthorized(oldB, Permission.MANAGE_INVENTORY));
        String oldGeneration = oldA.getSessionRevision();

        assertTrue(repositoryB.updateRoleIfCurrent(name, AccountRole.EMPLOYEE, AccountRole.CUSTOMER));
        User demoted = repositoryA.findByUsername(name).orElseThrow(AssertionError::new);
        assertNotEquals(oldGeneration, demoted.getSessionRevision());
        assertFalse(a.isAuthorized(oldA, Permission.MANAGE_INVENTORY));
        assertFalse(b.isAuthorized(oldB, Permission.MANAGE_INVENTORY));

        assertTrue(repositoryB.updateRoleIfCurrent(name, AccountRole.CUSTOMER, AccountRole.EMPLOYEE));
        User restored = repositoryB.findByUsername(name).orElseThrow(AssertionError::new);
        assertNotEquals(oldGeneration, restored.getSessionRevision(),
                "role restored must not restore original session generation");
        assertFalse(a.isAuthorized(oldA, Permission.MANAGE_INVENTORY));
        assertFalse(b.isAuthorized(oldB, Permission.MANAGE_INVENTORY));
        b.establishVerifiedSession(restored, credentials(name, password));
        assertTrue(b.isAuthorized(restored, Permission.MANAGE_INVENTORY));
    }

    @Test
    void deleteRecreateSameUsernameCannotReawakenPreviousSession() {
        String name = "reincarnated_customer";
        String samePassword = "SyntheticRebornPass123!";
        User original = seed(name, samePassword, AccountRole.CUSTOMER);
        RoleAuthorizationService a = gate(repositoryA);
        a.establishVerifiedSession(original, credentials(name, samePassword));
        assertTrue(a.isAuthorized(original, Permission.VIEW_OWNED_VEHICLES));
        String oldRevision = original.getSessionRevision();

        assertTrue(repositoryB.removeByUsername(name));
        assertFalse(a.isAuthorized(original, Permission.VIEW_OWNED_VEHICLES));
        TestAccounts.seed(repositoryB, AccountRole.CUSTOMER, name, samePassword);
        User reincarnated = repositoryB.findByUsername(name).orElseThrow(AssertionError::new);
        assertNotEquals(oldRevision, reincarnated.getSessionRevision());
        assertFalse(a.isAuthorized(original, Permission.VIEW_OWNED_VEHICLES));
        a.establishVerifiedSession(reincarnated, credentials(name, samePassword));
        assertTrue(a.isAuthorized(reincarnated, Permission.VIEW_OWNED_VEHICLES));
    }

    @Test
    void forgedUnboundAndMutatedPrincipalCannotAcquirePermission() {
        String name = "forge_customer";
        String secret = "SyntheticForgedPass123!";
        User verified = seed(name, secret, AccountRole.CUSTOMER);
        RoleAuthorizationService policy = gate(repositoryA);
        policy.establishVerifiedSession(verified, credentials(name, secret));
        assertTrue(policy.isAuthorized(verified, Permission.VIEW_INVENTORY));
        assertFalse(policy.isAuthorized(verified, Permission.MANAGE_INVENTORY));

        User copied = repositoryB.findByUsername(name).orElseThrow(AssertionError::new);
        assertFalse(policy.isAuthorized(copied, Permission.VIEW_INVENTORY),
                "caller-created equivalent User is not same authenticated principal");
        copied.setRole(AccountRole.ADMINISTRATOR);
        assertFalse(policy.isAuthorized(copied, Permission.MANAGE_USERS));
        verified.setRole(AccountRole.ADMINISTRATOR);
        assertFalse(policy.isAuthorized(verified, Permission.MANAGE_USERS));
        verified.setRole(AccountRole.CUSTOMER);
        assertFalse(policy.isAuthorized(verified, Permission.VIEW_INVENTORY),
                "mutated session must not automatically reawaken");
    }

    @Test
    void wrongCredentialOrStaleRevisionCannotEstablishTrustedJdbcSession() {
        String name = "stale_revision";
        String secret = "SyntheticRevisionPass123!";
        User persisted = seed(name, secret, AccountRole.CUSTOMER);
        RoleAuthorizationService policy = gate(repositoryA);
        assertThrows(SecurityException.class,
                () -> policy.establishVerifiedSession(persisted, credentials(name, "bad")));
        assertFalse(policy.isAuthorized(persisted, Permission.VIEW_INVENTORY));

        User forgedRevision = repositoryB.findByUsername(name).orElseThrow(AssertionError::new);
        forgedRevision.setSessionRevision(UUID.randomUUID().toString());
        assertThrows(SecurityException.class,
                () -> policy.establishVerifiedSession(forgedRevision, credentials(name, secret)));
        assertFalse(policy.isAuthorized(forgedRevision, Permission.VIEW_INVENTORY));
        policy.establishVerifiedSession(persisted, credentials(name, secret));
        assertTrue(policy.isAuthorized(persisted, Permission.VIEW_INVENTORY));
    }

    @Test
    void documentsKnownMissingRuntimeAccountIdAsReleaseBlockingGap() throws Exception {
        String name = "missing_account_id";
        String secret = "SyntheticMissingIdPass123!";
        User persisted = seed(name, secret, AccountRole.CUSTOMER);
        assertNull(persisted.getAccountId(),
                "KNOWN IAM-03 GAP: JDBC v5 mapper does not load an account incarnation ID");
        try (Connection c = owner.openConnection()) {
            assertEquals("0", read(c,
                "SELECT COUNT(*)::text FROM information_schema.columns "
                + "WHERE table_schema='" + schema + "' "
                + "AND table_name='accounts' AND column_name='account_id'"),
                "KNOWN IAM-03 GAP: ordinary v5 schema has no account_id");
        }
        // This explicitly witnesses the missing invariant. Do not label as
        // proof of production account-ID authorization, even when test passes.
        RoleAuthorizationService policy = gate(repositoryA);
        policy.establishVerifiedSession(persisted, credentials(name, secret));
        assertTrue(policy.isAuthorized(persisted, Permission.VIEW_INVENTORY),
                "v5 currently authorizes with a nonnull revision but null ID");
    }
}
