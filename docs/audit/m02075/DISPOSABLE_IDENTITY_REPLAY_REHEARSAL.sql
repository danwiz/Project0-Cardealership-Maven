-- REVIEW-ONLY disposable PG16 schema-v5 identity rehearsal. NOT a runtime migration.
-- Caller MUST verify isolated test database and schema, own the transaction, and roll back on failure.
-- Existing usernames are authoritative only within verified v5 foreign-key provenance.
ALTER TABLE accounts ADD COLUMN account_id UUID DEFAULT gen_random_uuid() NOT NULL;
ALTER TABLE accounts ADD CONSTRAINT m02075_account_id_unique UNIQUE(account_id);
ALTER TABLE accounts ADD CONSTRAINT m02075_account_identity_unique UNIQUE(username,account_id);
CREATE FUNCTION m02075_immutable_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.account_id IS DISTINCT FROM OLD.account_id OR NEW.username IS DISTINCT FROM OLD.username THEN
    RAISE EXCEPTION 'immutable account identity' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$$;
CREATE TRIGGER m02075_account_identity_guard BEFORE UPDATE ON accounts
FOR EACH ROW EXECUTE FUNCTION m02075_immutable_identity();

ALTER TABLE purchase_requests ADD COLUMN customer_account_id UUID;
UPDATE purchase_requests r SET customer_account_id=a.account_id FROM accounts a WHERE r.customer_name=a.username;
ALTER TABLE purchase_requests ALTER COLUMN customer_account_id SET NOT NULL;
ALTER TABLE purchase_requests ADD CONSTRAINT m02075_request_owner_fk FOREIGN KEY(customer_name,customer_account_id) REFERENCES accounts(username,account_id);

ALTER TABLE owned_vehicles ADD COLUMN owner_account_id UUID;
UPDATE owned_vehicles o SET owner_account_id=a.account_id FROM accounts a WHERE o.owner_username=a.username;
ALTER TABLE owned_vehicles ALTER COLUMN owner_account_id SET NOT NULL;
ALTER TABLE owned_vehicles ADD CONSTRAINT m02075_vehicle_owner_fk FOREIGN KEY(owner_username,owner_account_id) REFERENCES accounts(username,account_id);
ALTER TABLE owned_vehicles ADD CONSTRAINT m02075_ownership_identity_unique UNIQUE(ownership_id,owner_account_id);

ALTER TABLE payment_transactions ADD COLUMN customer_account_id UUID;
UPDATE payment_transactions p SET customer_account_id=a.account_id FROM accounts a WHERE p.customer_name=a.username;
ALTER TABLE payment_transactions ALTER COLUMN customer_account_id SET NOT NULL;
ALTER TABLE payment_transactions ALTER COLUMN ownership_id SET NOT NULL;
ALTER TABLE payment_transactions ADD CONSTRAINT m02075_payment_owner_fk FOREIGN KEY(customer_name,customer_account_id) REFERENCES accounts(username,account_id);
ALTER TABLE payment_transactions ADD CONSTRAINT m02075_payment_vehicle_fk FOREIGN KEY(ownership_id,customer_account_id) REFERENCES owned_vehicles(ownership_id,owner_account_id);
ALTER TABLE payment_transactions ADD CONSTRAINT m02075_receipt_identity_unique UNIQUE(transaction_id,customer_account_id,ownership_id,amount);

-- The receipt FK is deferred to allow reservation before posting within one SQL transaction.
-- Existing historical transactions receive no fabricated request keys.
CREATE TABLE m02075_payment_claims (
    customer_account_id UUID NOT NULL REFERENCES accounts(account_id),
    request_id VARCHAR(128) NOT NULL CHECK (request_id ~ '^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$'),
    ownership_id INTEGER NOT NULL,
    amount INTEGER NOT NULL CHECK(amount > 0),
    transaction_id VARCHAR(40) NOT NULL UNIQUE,
    PRIMARY KEY(customer_account_id,request_id),
    FOREIGN KEY(ownership_id,customer_account_id) REFERENCES owned_vehicles(ownership_id,owner_account_id),
    FOREIGN KEY(transaction_id,customer_account_id,ownership_id,amount)
        REFERENCES payment_transactions(transaction_id,customer_account_id,ownership_id,amount)
        DEFERRABLE INITIALLY DEFERRED
);
