-- =============================================================================
-- db/policies/008_tenants_policies.sql
--
-- Row Level Security policies for the `tenants` table.
--
-- SELECT: Publicly readable so prospective users and clients can resolve
--         subdomains (e.g., acme.localhost:5173 -> Acme Corp) before authentication.
-- INSERT: Allowed during organization registration.
-- UPDATE: Only tenant admins within their own tenant can update tenant metadata.
-- DELETE: Denied via RLS (implicit deny — no delete policy).
-- =============================================================================

ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenants FORCE ROW LEVEL SECURITY;

CREATE POLICY tenants_select ON tenants
    FOR SELECT
    USING (true);

CREATE POLICY tenants_insert ON tenants
    FOR INSERT
    WITH CHECK (true);

CREATE POLICY tenants_update ON tenants
    FOR UPDATE
    USING (
        id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
        AND app.is_tenant_admin()
    )
    WITH CHECK (
        id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
    );
