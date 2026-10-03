-- =============================================================================
-- db/policies/006_tasks_policies.sql
--
-- LAYER 2 (PERMISSIVE): RBAC for the `tasks` table.
--
-- SELECT: All project members can view tasks in their projects.
-- INSERT: Only project admins and managers can create tasks.
-- UPDATE: Project admins/managers can update any task. Assignees can update
--         only their own task (via app.is_task_assignee).
-- DELETE: Only project admins and managers can delete tasks.
-- =============================================================================

CREATE POLICY tasks_select ON tasks
    FOR SELECT
    USING (app.has_project_role(project_id, ARRAY['admin', 'manager', 'member']));

CREATE POLICY tasks_insert ON tasks
    FOR INSERT
    WITH CHECK (app.has_project_role(project_id, ARRAY['admin', 'manager']));

-- Admins/managers OR the assigned user can update.
CREATE POLICY tasks_update ON tasks
    FOR UPDATE
    USING (
        app.has_project_role(project_id, ARRAY['admin', 'manager'])
        OR app.is_task_assignee(assignee_id)
    )
    WITH CHECK (
        app.has_project_role(project_id, ARRAY['admin', 'manager'])
        OR app.is_task_assignee(assignee_id)
    );

CREATE POLICY tasks_delete ON tasks
    FOR DELETE
    USING (app.has_project_role(project_id, ARRAY['admin', 'manager']));
