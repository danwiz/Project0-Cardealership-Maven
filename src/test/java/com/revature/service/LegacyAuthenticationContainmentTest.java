package com.revature.service;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.junit.Test;

import com.revature.cardealer.CarDealership;
import com.revature.cardealer.User;

/** Exact-master P0 containment, not production IAM or independent AppSec review. */
public class LegacyAuthenticationContainmentTest {
    private static String unique() {
        return "auth-" + UUID.randomUUID();
    }

    private static User credentials(String name, String password) {
        User user = new User();
        user.setUsername(name);
        user.setPassword(password);
        return user;
    }

    @Test
    public void customerLoginRequiresCorrectStoredCredentials() {
        String name = unique();
        new CustomerLoginService().registerUser(name, "correct-training-secret-001");
        CustomerLoginService customer = new CustomerLoginService();
        assertTrue(customer.authenticateUser(credentials(name, "correct-training-secret-001")));
        assertFalse(customer.authenticateUser(credentials(name, "wrong-training-secret-002")));
        assertFalse(customer.authenticateUser(credentials(unique(), "correct-training-secret-001")));
        assertFalse(customer.authenticateUser(null));
        assertFalse(customer.authenticateUser(credentials(name, null)));
    }

    @Test
    public void newServiceConstructorDoesNotEraseAnotherCustomersAccount() {
        String name = unique();
        UserLoginService first = new UserLoginService();
        first.registerUser(name, "training-secret-003");
        assertTrue(new UserLoginService().authenticateUser(credentials(name, "training-secret-003")));
        assertTrue(new CustomerLoginService().authenticateUser(credentials(name, "training-secret-003")));
        assertTrue(new UserLoginService().authenticateUser(credentials(name, "training-secret-003")));
        // Public account enumeration is now deliberately disabled.
    }

    @Test
    public void privilegedServicesDenyEvenValidCustomerPassword() {
        String name = unique();
        new CustomerLoginService().registerUser(name, "training-secret-004");
        User validCustomer = credentials(name, "training-secret-004");
        assertFalse(new EmployeeLoginService().authenticateUser(validCustomer));
        assertFalse(new AdminLoginService().authenticateUser(validCustomer));
        assertFalse(new EmployeeLoginService().authenticateUser(credentials(unique(), "made-up-secret")));
        assertFalse(new AdminLoginService().authenticateUser(null));
    }

    @Test
    public void privilegedSelfProvisioningIsDenied() {
        try {
            new EmployeeLoginService().registerUser(unique(), "training-secret-005");
            fail("employee signup must be blocked");
        } catch (SecurityException expected) {
            // expected deny
        }
        try {
            new AdminLoginService().registerUser(unique(), "training-secret-006");
            fail("administrator signup must be blocked");
        } catch (SecurityException expected) {
            // expected deny
        }
        try {
            new AdminLoginService().deleteAllUsers();
            fail("actorless admin operation must be blocked");
        } catch (SecurityException expected) {
            // expected deny
        }
    }

    @Test
    public void accountDeletionWithoutAuthenticatedAdministratorIsDenied() {
        String name = unique();
        new UserLoginService().registerUser(name, "training-secret-007");
        try {
            new UserLoginService().removeUser(credentials(name, "training-secret-007"));
            fail("actorless deletion must be blocked");
        } catch (SecurityException expected) {
            // expected deny
        }
        assertTrue(new CustomerLoginService().authenticateUser(credentials(name, "training-secret-007")));
    }

    @Test
    public void duplicateUsernamesCannotOverwriteExistingPassword() {
        String name = unique();
        UserLoginService service = new UserLoginService();
        service.registerUser(name, "training-secret-008");
        try {
            new CustomerLoginService().registerUser(name, "attacker-password-009");
            fail("duplicate identity must be rejected");
        } catch (IllegalArgumentException expected) {
            // expected deny
        }
        assertTrue(service.authenticateUser(credentials(name, "training-secret-008")));
        assertFalse(service.authenticateUser(credentials(name, "attacker-password-009")));
    }

    @Test
    public void supportsMoreThanTenIndependentCustomerAccounts() {
        UserLoginService service = new UserLoginService();
        String[] names = new String[12];
        for (int i = 0; i < names.length; i++) {
            names[i] = unique();
            service.registerUser(names[i], "training-secret-010");
        }
        for (String name : names) {
            assertTrue(service.authenticateUser(credentials(name, "training-secret-010")));
        }
    }

    @Test
    public void registrationDoesNotReturnSecretOrStoredHash() {
        String name = unique();
        User receipt = new UserLoginService().registerUser(name, "training-secret-011");
        assertTrue(name.equals(receipt.getUsername()));
        assertNull("must not expose plaintext or hash", receipt.getPassword());
        assertTrue(new UserLoginService().authenticateUser(credentials(name, "training-secret-011")));
    }

    @Test
    public void neitherRegistrationNorAuthenticationPrintsPassword() throws Exception {
        String name = unique();
        String secret = "training-secret-012";
        PrintStream old = System.out;
        ByteArrayOutputStream captured = new ByteArrayOutputStream();
        try {
            System.setOut(new PrintStream(captured, true, StandardCharsets.UTF_8.name()));
            new UserLoginService().registerUser(name, secret);
            assertTrue(new CustomerLoginService().authenticateUser(credentials(name, secret)));
            assertFalse(new CustomerLoginService().authenticateUser(credentials(name, "wrong-training-secret")));
        } finally {
            System.setOut(old);
        }
        String output = captured.toString(StandardCharsets.UTF_8.name());
        assertFalse("password must not be logged", output.contains(secret));
        assertFalse("hash format must not be logged", output.contains("pbkdf2$"));
    }

    @Test
    public void rejectsMalformedAndBlankCredentials() {
        UserLoginService service = new UserLoginService();
        for (String bad : new String[] {"", "   ", " odd ", null}) {
            try {
                service.registerUser(bad, "training-secret-013");
                fail("bad username must be rejected");
            } catch (IllegalArgumentException expected) {
                // expected
            }
        }
        try {
            service.registerUser(unique(), "");
            fail("blank password must be rejected");
        } catch (IllegalArgumentException expected) {
            // expected
        }
        assertFalse(service.authenticateUser(credentials("", "training-secret-013")));
    }

    @Test
    public void passwordHashesAreSaltedAndTamperingFailsClosed() {
        String hash1 = Pbkdf2CredentialCodec.hash("training-secret-014");
        String hash2 = Pbkdf2CredentialCodec.hash("training-secret-014");
        assertFalse("per-account salt must differ", hash1.equals(hash2));
        assertTrue(Pbkdf2CredentialCodec.matches("training-secret-014", hash1));
        assertFalse(Pbkdf2CredentialCodec.matches("wrong", hash1));
        assertFalse(Pbkdf2CredentialCodec.matches("training-secret-014",
                "pbkdf2$999999999$AA==$AA=="));
        assertFalse(Pbkdf2CredentialCodec.matches("training-secret-014", "plaintext"));
        assertFalse(Pbkdf2CredentialCodec.matches(null, hash1));
    }
    @Test
    public void legacySnapshotAccessRequiresVerifiedAdministrator() {
        CarDealership app = new CarDealership();
        try {
            app.loadData();
            fail("unauthenticated load must be blocked");
        } catch (SecurityException expected) {
            // expected
        }
        try {
            app.saveData();
            fail("unauthenticated save must be blocked");
        } catch (SecurityException expected) {
            // expected
        }
    }

}
