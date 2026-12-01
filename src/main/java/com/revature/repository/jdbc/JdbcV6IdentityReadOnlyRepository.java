package com.revature.repository.jdbc;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

import com.revature.cardealer.AccountRole;
import com.revature.cardealer.User;
import com.revature.service.UserAccountRepository;

/**
 * IAM-03 REVIEW CANDIDATE: a strict v6 PostgreSQL identity reader suitable for
 * controlled integration testing of RoleAuthorizationService.
 *
 * This is intentionally NOT automatically wired into normal runtime (which
 * requires v5). It has no writes, enumeration, migration or public provisioning
 * authority. It cannot approve production account or payment changes.
 */
public final class JdbcV6IdentityReadOnlyRepository implements UserAccountRepository {
    private final JdbcDatabase database;

    public JdbcV6IdentityReadOnlyRepository(JdbcDatabase database) {
        this.database = Objects.requireNonNull(database, "database");
        if (this.database.schemaVersion() != 6) {
            throw new SecurityException("v6 account identity schema is required");
        }
    }

    @Override
    public Optional<User> findByUsername(String username) {
        if (username == null || username.isBlank()) return Optional.empty();
        if (database.schemaVersion() != 6) {
            throw new SecurityException("account identity schema version drift");
        }
        String sql = "SELECT username, encoded_credential, role, "
                + "session_revision, account_id FROM accounts WHERE username = ?";
        try (Connection c = database.openConnection();
                PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setString(1, username);
            try (ResultSet rows = ps.executeQuery()) {
                if (!rows.next()) return Optional.empty();
                return Optional.of(mapVerifiedIdentity(rows));
            }
        } catch (SQLException e) {
            throw new IllegalStateException("could not read verified v6 identity", e);
        }
    }

    private static User mapVerifiedIdentity(ResultSet row) throws SQLException {
        String username = row.getString("username");
        String hash = row.getString("encoded_credential");
        String role = row.getString("role");
        String revision = row.getString("session_revision");
        String accountId = row.getString("account_id");
        if (username == null || username.isBlank()
                || hash == null || hash.isBlank()
                || role == null || role.isBlank()
                || revision == null || accountId == null) {
            throw new SecurityException("incomplete persisted v6 account identity");
        }
        // UUID parsing is deliberately strict: corrupt data must not become a
        // null, blank, caller-chosen, or guessed identity fallback.
        UUID.fromString(revision);
        UUID.fromString(accountId);
        User user = new User();
        user.setUsername(username);
        user.setPassword(hash);
        user.setRole(AccountRole.valueOf(role));
        user.setSessionRevision(revision);
        user.setAccountId(accountId);
        return user;
    }

    @Override
    public User save(User ignored) {
        throw new SecurityException("review-only v6 reader may not create accounts");
    }

    @Override
    public boolean updateCredentialIfCurrent(String username, String oldHash, String newHash) {
        throw new SecurityException("review-only v6 reader may not change credentials");
    }

    @Override
    public boolean updateRoleIfCurrent(String username, AccountRole oldRole, AccountRole newRole) {
        throw new SecurityException("review-only v6 reader may not change roles");
    }

    @Override
    public boolean removeByUsername(String username) {
        throw new SecurityException("review-only v6 reader may not delete accounts");
    }

    @Override
    public List<User> findAll() {
        throw new SecurityException("account enumeration requires an authorized administrative service");
    }
}
