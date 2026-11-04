-- migrate:up

-- Events such as a failed sign-in happen before any tenant exists.
ALTER TABLE audit_log ALTER COLUMN tenant_id DROP NOT NULL;

-- migrate:down
