-- =============================================================================
-- db/policies/007_invitations_policies.sql
--
-- LAYER 2 (PERMISSIVE): RBAC for the `invitations` table.
--
-- All operations are gated to tenant admins only (app.is_tenant_admin()).
-- The `invitation/accept` endpoint bypasses these policies entirely by using
-- the app.accept_invitation() SECURITY DEFINER stored procedure, which does
-- not require an authenticated session context.
-- =============================================================================

CREATE POLICY invitations_select ON invitations
    FOR SELECT
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
        AND app.is_tenant_admin()
    );

CREATE POLICY invitations_insert ON invitations
    FOR INSERT
    WITH CHECK (
        tenant_id  = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
        AND app.is_tenant_admin()
        AND invited_by = NULLIF(current_setting('app.current_user_id', true), '')::uuid
    );

CREATE POLICY invitations_update ON invitations
    FOR UPDATE
    USING (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
        AND app.is_tenant_admin()
    )
    WITH CHECK (
        tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
        AND app.is_tenant_admin()
    );
