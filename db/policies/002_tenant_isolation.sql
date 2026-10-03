-- =============================================================================
-- db/policies/002_tenant_isolation.sql
--
-- LAYER 1: RESTRICTIVE cross-table tenant isolation policies.
--
-- These policies run FIRST and act as an absolute gate. No row can be seen
-- or mutated by any user unless its tenant_id matches the value in the
-- session GUC variable `app.current_tenant_id` — set by the application on
-- every authenticated request via:
--   SELECT set_config('app.current_tenant_id', <uuid>, true)
--
-- AS RESTRICTIVE means these policies are ANDed (not ORed) with all
-- permissive policies below. Even if a permissive policy allows access,
-- the restrictive policy must also pass.
-- =============================================================================

CREATE POLICY tenant_isolation_users_policy
    ON users
    AS RESTRICTIVE
    FOR ALL
    USING     (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
    WITH CHECK(tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);

CREATE POLICY tenant_isolation_projects_policy
    ON projects
    AS RESTRICTIVE
    FOR ALL
    USING     (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
    WITH CHECK(tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);

CREATE POLICY tenant_isolation_project_members_policy
    ON project_members
    AS RESTRICTIVE
    FOR ALL
    USING     (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
    WITH CHECK(tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);

CREATE POLICY tenant_isolation_tasks_policy
    ON tasks
    AS RESTRICTIVE
    FOR ALL
    USING     (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
    WITH CHECK(tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);

CREATE POLICY tenant_isolation_invitations_policy
    ON invitations
    AS RESTRICTIVE
    FOR ALL
    USING     (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
    WITH CHECK(tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);
