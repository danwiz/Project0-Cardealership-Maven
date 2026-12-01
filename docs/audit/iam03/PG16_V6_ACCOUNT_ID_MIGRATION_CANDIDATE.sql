-- IAM-03 / 2026-12-01 — REVIEW-ONLY V5->V6 PostgreSQL16 account-ID candidate.
-- NOT a production migrator; not invoked from JdbcDatabase.migrate(), startup, or CI
-- against a non-disposable environment. An isolated authorized caller owns the
-- single transaction and MUST rollback the whole script on any failure.
-- Preconditions: isolated fresh PG16 schema at precisely version 5, complete
-- historical user/ownership/payment provenance, no concurrent production writes.
-- Account UUIDs are DB-generated, not derived from caller-controlled usernames.

ALTER TABLE accounts ADD COLUMN account_id UUID NOT NULL DEFAULT gen_random_uuid();
ALTER TABLE accounts ADD CONSTRAINT iam03_account_id_unique UNIQUE (account_id);
ALTER TABLE accounts ADD CONSTRAINT iam03_account_name_id_unique UNIQUE (username, account_id);

-- Preserve account incarnation and username; neither may be silently rebound
-- to another historical finance owner after IDs become authoritative.
CREATE FUNCTION iam03_prevent_identity_rewrite() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $identity$
BEGIN
    IF NEW.account_id IS DISTINCT FROM OLD.account_id
       OR NEW.username IS DISTINCT FROM OLD.username THEN
        RAISE EXCEPTION 'immutable account identity' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$identity$;
REVOKE ALL ON FUNCTION iam03_prevent_identity_rewrite() FROM PUBLIC;
CREATE TRIGGER iam03_account_identity_immutable
BEFORE UPDATE ON accounts
FOR EACH ROW EXECUTE FUNCTION iam03_prevent_identity_rewrite();

-- Original v5 username FKs remain intact; new composite FKs prevent a
-- caller from assigning the correct UUID to the wrong legacy username.
ALTER TABLE purchase_requests ADD COLUMN customer_account_id UUID;
UPDATE purchase_requests AS request
SET customer_account_id = account.account_id
FROM accounts AS account
WHERE request.customer_name = account.username;
ALTER TABLE purchase_requests ALTER COLUMN customer_account_id SET NOT NULL;
ALTER TABLE purchase_requests ADD CONSTRAINT iam03_request_account_fk
FOREIGN KEY (customer_name, customer_account_id)
REFERENCES accounts (username, account_id);

ALTER TABLE owned_vehicles ADD COLUMN owner_account_id UUID;
UPDATE owned_vehicles AS vehicle
SET owner_account_id = account.account_id
FROM accounts AS account
WHERE vehicle.owner_username = account.username;
ALTER TABLE owned_vehicles ALTER COLUMN owner_account_id SET NOT NULL;
ALTER TABLE owned_vehicles ADD CONSTRAINT iam03_vehicle_account_fk
FOREIGN KEY (owner_username, owner_account_id)
REFERENCES accounts (username, account_id);
ALTER TABLE owned_vehicles ADD CONSTRAINT iam03_ownership_identity_unique
UNIQUE (ownership_id, owner_account_id);

-- A pre-v6 payment with missing ownership or a mismatched customer/vehicle
-- is ambiguous. Fail the WHOLE transaction instead of guessing ownership.
ALTER TABLE payment_transactions ADD COLUMN customer_account_id UUID;
UPDATE payment_transactions AS payment
SET customer_account_id = account.account_id
FROM accounts AS account
WHERE payment.customer_name = account.username;
ALTER TABLE payment_transactions ALTER COLUMN customer_account_id SET NOT NULL;
ALTER TABLE payment_transactions ALTER COLUMN ownership_id SET NOT NULL;
ALTER TABLE payment_transactions ADD CONSTRAINT iam03_payment_account_fk
FOREIGN KEY (customer_name, customer_account_id)
REFERENCES accounts (username, account_id);
ALTER TABLE payment_transactions ADD CONSTRAINT iam03_payment_vehicle_fk
FOREIGN KEY (ownership_id, customer_account_id)
REFERENCES owned_vehicles (ownership_id, owner_account_id);

-- Existing ownership_id/payment_plan/contract/transaction primary keys,
-- balances, settlement evidence and monetary values are never rewritten.
-- The migration version is committed LAST in the caller-owned transaction.
INSERT INTO schema_history (version, description)
VALUES (6, 'REVIEW CANDIDATE: immutable account ID and owner attribution');
