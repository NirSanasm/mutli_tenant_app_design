-- =============================================================================
-- db/functions/003_is_tenant_admin.sql
--
-- Returns true if the currently authenticated user has tenant_role = 'admin'
-- in the users table. Used by invitation policies to gate who can send invites.
--
-- NOTE: This function does NOT use SECURITY DEFINER because it queries the
-- `users` table which has its own RLS tenant_isolation policy. Since the
-- session GUC variables are already set before the policy runs, the query
-- will naturally be scoped to the correct tenant.
-- =============================================================================

CREATE OR REPLACE FUNCTION app.is_tenant_admin()
RETURNS boolean
LANGUAGE sql
STABLE
AS $$
    SELECT EXISTS (
        SELECT 1 FROM users u
        WHERE u.id          = NULLIF(current_setting('app.current_user_id',   true), '')::uuid
          AND u.tenant_role = 'admin'
    );
$$;

REVOKE ALL ON FUNCTION app.is_tenant_admin() FROM PUBLIC;
GRANT  EXECUTE ON FUNCTION app.is_tenant_admin() TO fastapi_user;
