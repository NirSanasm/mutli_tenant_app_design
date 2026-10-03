-- =============================================================================
-- db/functions/002_is_task_assignee.sql
--
-- Returns true if the given assignee_id matches the currently authenticated
-- user. Used by the tasks_update policy to allow assignees to update their
-- own tasks without requiring admin/manager role.
--
-- Kept as a separate helper (rather than inlining the check) so that:
--  - The tasks UPDATE policy expression stays readable.
--  - The null-safety and GUC-parsing logic is centralised.
-- =============================================================================

CREATE OR REPLACE FUNCTION app.is_task_assignee(p_assignee_id uuid)
RETURNS boolean
LANGUAGE sql
SECURITY DEFINER
STABLE
SET search_path = public, pg_temp
AS $$
    SELECT p_assignee_id IS NOT NULL
       AND p_assignee_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid;
$$;

REVOKE ALL ON FUNCTION app.is_task_assignee(uuid) FROM PUBLIC;
GRANT  EXECUTE ON FUNCTION app.is_task_assignee(uuid) TO fastapi_user;
