-- =============================================================================
-- db/policies/005_project_members_policies.sql
--
-- LAYER 2 (PERMISSIVE): RBAC for the `project_members` table.
--
-- SELECT: All project members can see who else is in the project.
-- INSERT: 
--   - Allow project creator (first member) when project is empty
--   - Tenant admin can add members
--   - Project admins can add any role; managers can add 'member' or 'manager'
-- UPDATE: Only project admins can change member roles.
-- DELETE: Admins and managers can remove members, but never another admin.
-- =============================================================================

CREATE POLICY pm_select ON project_members
    FOR SELECT
    USING (app.has_project_role(project_id, ARRAY['admin', 'manager', 'member']));

-- Allow first member (creator), tenant admin, or project admin/manager
CREATE POLICY pm_insert ON project_members
    FOR INSERT
    WITH CHECK (
        app.is_project_empty(project_id)
        OR app.is_tenant_admin()
        OR (
            app.has_project_role(project_id, ARRAY['admin', 'manager'])
            AND (
                app.has_project_role(project_id, ARRAY['admin'])
                OR (
                    app.has_project_role(project_id, ARRAY['manager'])
                    AND role IN ('member', 'manager')
                )
            )
        )
    );

CREATE POLICY pm_update ON project_members
    FOR UPDATE
    USING     (app.has_project_role(project_id, ARRAY['admin']))
    WITH CHECK(app.has_project_role(project_id, ARRAY['admin']));

-- Admins/managers can remove members, but cannot remove an admin.
CREATE POLICY pm_delete ON project_members
    FOR DELETE
    USING (
        app.has_project_role(project_id, ARRAY['admin', 'manager'])
        AND role::text != 'admin'
    );
