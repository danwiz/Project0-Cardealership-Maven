package com.revature.service;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.Test;

import com.revature.cardealer.User;

/**
 * Legacy process-local credential lifecycle guardrails.
 * Does NOT test durable identity, cross-process revocation or real IAM.
 */
public class LegacyCredentialLifecycleTest {
    private static String unique() {
        return "lifecycle-" + UUID.randomUUID();
    }

    private static User credentials(String name, String password) {
        User input = new User();
        input.setUsername(name);
        input.setPassword(password);
        return input;
    }

    @Test
    public void authenticatedRotationReplacesStoredCredentialAcrossInstances() {
        String name = unique();
        new CustomerLoginService().registerUser(name, "old-training-secret-101");
        UserLoginService second = new UserLoginService();
        assertTrue(second.changePassword(credentials(name, "old-training-secret-101"),
                "new-training-secret-102"));
        assertFalse(new CustomerLoginService().authenticateUser(
                credentials(name, "old-training-secret-101")));
        assertTrue(new CustomerLoginService().authenticateUser(
                credentials(name, "new-training-secret-102")));
    }

    @Test
    public void incorrectCurrentPasswordCannotRotateOrOverwrite() {
        String name = unique();
        UserLoginService service = new UserLoginService();
        service.registerUser(name, "old-training-secret-103");
        assertFalse(service.changePassword(credentials(name, "wrong-training-secret"),
                "new-training-secret-104"));
        assertTrue(service.authenticateUser(credentials(name, "old-training-secret-103")));
        assertFalse(service.authenticateUser(credentials(name, "new-training-secret-104")));
    }

    @Test
    public void nullMissingOrUnknownAccountCannotRotate() {
        UserLoginService service = new UserLoginService();
        assertFalse(service.changePassword(null, "training-secret-105"));
        assertFalse(service.changePassword(credentials(unique(), "training-secret-105"),
                "training-secret-106"));
        assertFalse(service.changePassword(credentials(null, "training-secret-105"),
                "training-secret-106"));
        assertFalse(service.changePassword(credentials(unique(), null),
                "training-secret-106"));
    }

    @Test
    public void reusingExistingPasswordDoesNotReplaceHash() {
        String name = unique();
        UserLoginService service = new UserLoginService();
        service.registerUser(name, "same-training-secret-107");
        assertFalse(service.changePassword(credentials(name, "same-training-secret-107"),
                "same-training-secret-107"));
        assertTrue(service.authenticateUser(credentials(name, "same-training-secret-107")));
    }

    @Test
    public void invalidReplacementNeverChangesPersistedInProcessCredential() {
        String name = unique();
        UserLoginService service = new UserLoginService();
        service.registerUser(name, "old-training-secret-108");
        for (String bad : new String[] {null, "", "  ", "x".repeat(1025)}) {
            try {
                service.changePassword(credentials(name, "old-training-secret-108"), bad);
                fail("invalid new secret must be rejected");
            } catch (IllegalArgumentException expected) {
                // intentionally fail closed
            }
        }
        assertTrue(service.authenticateUser(credentials(name, "old-training-secret-108")));
    }

    @Test
    public void legacyIdentityEnumerationHasNoAnonymousBypass() {
        String name = unique();
        UserLoginService service = new UserLoginService();
        service.registerUser(name, "training-secret-109");
        try {
            service.getUserNames();
            fail("legacy public listing must deny without a trusted administrator");
        } catch (SecurityException expected) {
            // deny; normal verified login still works
        }
        assertTrue(service.authenticateUser(credentials(name, "training-secret-109")));
    }

    @Test
    public void concurrentSameOldCredentialRotationsHaveSingleWinner() throws Exception {
        String name = unique();
        String original = "old-training-secret-110";
        UserLoginService service = new UserLoginService();
        service.registerUser(name, original);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<Boolean> first = pool.submit(() -> {
                start.await();
                return new UserLoginService().changePassword(credentials(name, original),
                        "first-training-secret-111");
            });
            Future<Boolean> second = pool.submit(() -> {
                start.await();
                return new UserLoginService().changePassword(credentials(name, original),
                        "second-training-secret-112");
            });
            start.countDown();
            boolean a = first.get(45, TimeUnit.SECONDS);
            boolean b = second.get(45, TimeUnit.SECONDS);
            assertTrue("one CAS update must succeed and the other must reject", a != b);
            assertFalse(service.authenticateUser(credentials(name, original)));
            assertTrue(service.authenticateUser(credentials(name,
                    a ? "first-training-secret-111" : "second-training-secret-112")));
            assertFalse(service.authenticateUser(credentials(name,
                    a ? "second-training-secret-112" : "first-training-secret-111")));
        } finally {
            pool.shutdownNow();
        }
    }

    @Test
    public void rotationDoesNotPrintEitherPasswordOrEncodedHash() throws Exception {
        String name = unique();
        UserLoginService service = new UserLoginService();
        String oldSecret = "old-training-secret-113";
        String newSecret = "new-training-secret-114";
        service.registerUser(name, oldSecret);
        PrintStream original = System.out;
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try {
            System.setOut(new PrintStream(buffer, true, StandardCharsets.UTF_8.name()));
            assertTrue(service.changePassword(credentials(name, oldSecret), newSecret));
        } finally {
            System.setOut(original);
        }
        String log = buffer.toString(StandardCharsets.UTF_8.name());
        assertFalse(log.contains(oldSecret));
        assertFalse(log.contains(newSecret));
        assertFalse(log.contains("pbkdf2$"));
    }
}
