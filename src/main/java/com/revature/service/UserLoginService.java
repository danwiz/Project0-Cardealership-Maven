package com.revature.service;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import com.revature.cardealer.User;

/**
 * Interim fail-closed authentication for the legacy local training console.
 *
 * Stores hashed credentials without exposing internal account records. The
 * process-local registry is NOT a durable, distributed or production identity
 * provider; migration must include verified roles, revocation and persistence.
 */
public class UserLoginService {
    private static final ConcurrentMap<String, String> PASSWORD_HASHES =
            new ConcurrentHashMap<>();

    public User registerUser(String username, String password) {
        if (username == null || username.isBlank() || username.length() > 128
                || !username.equals(username.trim())) {
            throw new IllegalArgumentException("invalid username");
        }
        String encoded = Pbkdf2CredentialCodec.hash(password);
        if (PASSWORD_HASHES.putIfAbsent(username, encoded) != null) {
            throw new IllegalArgumentException("username is already registered");
        }
        // Never return the stored password hash or caller's raw password.
        User receipt = new User();
        receipt.setUsername(username);
        return receipt;
    }

    /**
     * An actorless removal request must not remove a protected account.
     * Real account administration requires a separate verified-role service.
     */
    public void removeUser(User user) {
        throw new SecurityException("authenticated administrator provisioning is required");
    }

    public boolean authenticateUser(User credentials) {
        if (credentials == null || credentials.getUsername() == null
                || credentials.getUsername().isBlank() || credentials.getPassword() == null) {
            return false;
        }
        String hash = PASSWORD_HASHES.get(credentials.getUsername());
        return hash != null && Pbkdf2CredentialCodec.matches(credentials.getPassword(), hash);
    }

    /**
     * Legacy local-only credential rotation: valid current credentials and an
     * atomic compare-and-swap against the exact stored password hash are
     * mandatory. This prevents lost updates and stale-password retry success.
     *
     * This DOES NOT issue/revoke authenticated sessions, persist account data,
     * or change roles. Those require the approved durable identity provider.
     */
    public boolean changePassword(User currentCredentials, String replacementPassword) {
        if (currentCredentials == null || currentCredentials.getUsername() == null
                || currentCredentials.getUsername().isBlank()
                || currentCredentials.getPassword() == null) {
            return false;
        }
        // Invalid replacement must never change the existing stored credential.
        if (replacementPassword == null || replacementPassword.isBlank()
                || replacementPassword.length() > 1024) {
            throw new IllegalArgumentException("replacement password must be nonblank and within bounds");
        }

        String username = currentCredentials.getUsername();
        String expectedHash = PASSWORD_HASHES.get(username);
        if (expectedHash == null
                || !Pbkdf2CredentialCodec.matches(currentCredentials.getPassword(), expectedHash)
                || Pbkdf2CredentialCodec.matches(replacementPassword, expectedHash)) {
            return false;
        }
        String rotatedHash = Pbkdf2CredentialCodec.hash(replacementPassword);
        return PASSWORD_HASHES.replace(username, expectedHash, rotatedHash);
    }

    /**
     * Enumeration of usernames has no authenticated administrative caller in
     * the legacy API. The list endpoint must fail closed until real RBAC is
     * integrated. The method is intentionally retained for binary compatibility.
     */
    @Deprecated
    public String[] getUserNames() {
        throw new SecurityException("listing accounts requires a verified administrator");
    }
}
