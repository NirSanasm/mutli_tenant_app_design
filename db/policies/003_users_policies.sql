-- =============================================================================
-- db/policies/003_users_policies.sql
--
-- LAYER 2 (PERMISSIVE): RBAC for the `users` table.
--
-- SELECT: Any user can see other users in their tenant (tenant isolation
--         policy above already scopes this to the right tenant).
-- INSERT: Allowed only if the inserted row's tenant_id matches the session.
--         This covers the /register endpoint which manually sets the GUC.
-- UPDATE: Users can only update their own row (profile changes).
-- DELETE: Not permitted via RLS (no policy = implicit deny for DELETE).
-- =============================================================================

CREATE POLICY users_select ON users
    FOR SELECT
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);

CREATE POLICY users_insert ON users
    FOR INSERT
    WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);

CREATE POLICY users_update ON users
    FOR UPDATE
    USING     (id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)
    WITH CHECK(id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);
