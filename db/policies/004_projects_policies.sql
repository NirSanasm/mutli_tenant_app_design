-- =============================================================================
-- db/policies/004_projects_policies.sql
--
-- LAYER 2 (PERMISSIVE): RBAC for the `projects` table.
--
-- SELECT: Project members (any role) can view projects they belong to.
-- INSERT: Any authenticated tenant user can create a project. The /create_project
--         endpoint immediately adds the creator as project admin in the same
--         transaction, so orphan projects cannot exist.
-- UPDATE: Only project admins can update project details.
-- DELETE: Only project admins can delete a project (cascades to tasks/members).
-- =============================================================================

CREATE POLICY projects_select ON projects
    FOR SELECT
    USING (app.has_project_role(id, ARRAY['admin', 'manager', 'member']));

-- Allow any tenant-scoped user to create a project.
-- The restrictive tenant_isolation_projects_policy still gates tenant_id.
CREATE POLICY projects_insert ON projects
    FOR INSERT
    WITH CHECK (true);

CREATE POLICY projects_update ON projects
    FOR UPDATE
    USING     (app.has_project_role(id, ARRAY['admin']))
    WITH CHECK(app.has_project_role(id, ARRAY['admin']));

CREATE POLICY projects_delete ON projects
    FOR DELETE
    USING (app.has_project_role(id, ARRAY['admin']));
