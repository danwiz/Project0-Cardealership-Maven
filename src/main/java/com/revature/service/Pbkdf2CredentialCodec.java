package com.revature.service;

import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.spec.InvalidKeySpecException;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.Base64;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

/**
 * Narrow legacy-console containment: salted PBKDF2 storage with bounded
 * verification. No remote identity, durable session, or provisioning implied.
 */
final class Pbkdf2CredentialCodec {
    private static final String ALGORITHM = "PBKDF2WithHmacSHA256";
    private static final String FORMAT = "pbkdf2";
    private static final int ITERATIONS = 600_000;
    private static final int MAX_VERIFY_ITERATIONS = 2_000_000;
    private static final int SALT_BYTES = 16;
    private static final int DERIVED_BYTES = 32;
    private static final int MAX_ENCODED_CHARS = 512;
    private static final int MAX_PASSWORD_CHARS = 1024;
    private static final SecureRandom RANDOM = new SecureRandom();

    private Pbkdf2CredentialCodec() {}

    static String hash(String password) {
        if (password == null || password.isBlank() || password.length() > MAX_PASSWORD_CHARS) {
            throw new IllegalArgumentException("password must be nonblank and within supported length");
        }
        byte[] salt = new byte[SALT_BYTES];
        RANDOM.nextBytes(salt);
        byte[] derived = derive(password, salt, ITERATIONS);
        try {
            return FORMAT + "$" + ITERATIONS + "$"
                    + Base64.getEncoder().encodeToString(salt) + "$"
                    + Base64.getEncoder().encodeToString(derived);
        } finally {
            Arrays.fill(derived, (byte) 0);
        }
    }

    static boolean matches(String password, String encoded) {
        if (password == null || password.isBlank() || password.length() > MAX_PASSWORD_CHARS
                || encoded == null || encoded.length() > MAX_ENCODED_CHARS) {
            return false;
        }
        String[] fields = encoded.split("\\$", -1);
        if (fields.length != 4 || !FORMAT.equals(fields[0])) {
            return false;
        }
        try {
            int iterations = Integer.parseInt(fields[1]);
            if (iterations < ITERATIONS || iterations > MAX_VERIFY_ITERATIONS) {
                return false;
            }
            byte[] salt = Base64.getDecoder().decode(fields[2]);
            byte[] expected = Base64.getDecoder().decode(fields[3]);
            if (salt.length != SALT_BYTES || expected.length != DERIVED_BYTES) {
                return false;
            }
            byte[] actual = derive(password, salt, iterations);
            try {
                return MessageDigest.isEqual(expected, actual);
            } finally {
                Arrays.fill(actual, (byte) 0);
            }
        } catch (IllegalArgumentException exception) {
            return false;
        }
    }

    private static byte[] derive(String password, byte[] salt, int iterations) {
        char[] chars = password.toCharArray();
        PBEKeySpec spec = new PBEKeySpec(chars, salt, iterations, DERIVED_BYTES * 8);
        Arrays.fill(chars, '\0');
        try {
            return SecretKeyFactory.getInstance(ALGORITHM).generateSecret(spec).getEncoded();
        } catch (NoSuchAlgorithmException | InvalidKeySpecException exception) {
            throw new IllegalStateException("PBKDF2 credential verification unavailable", exception);
        } finally {
            spec.clearPassword();
        }
    }
}
