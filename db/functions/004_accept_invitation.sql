-- =============================================================================
-- db/functions/004_accept_invitation.sql
--
-- Atomic invitation acceptance. Validates the token, creates the user, and
-- marks the invitation accepted — all within a single transaction.
--
-- Why a stored procedure instead of application code?
--   The invitation is created by an authenticated tenant admin. The user
--   accepting it is NOT yet in the system and has no JWT. A SECURITY DEFINER
--   function is the only safe way to INSERT into `users` (which is
--   RLS-protected) without setting a tenant context, because the function
--   body runs as the owner (postgres) and we explicitly validate the token
--   before touching any data.
--
-- Error codes (SQLSTATE):
--   P0001 — token not found or already used
--   P0002 — invitation has expired
--   P0003 — user with that email already exists
-- =============================================================================

CREATE OR REPLACE FUNCTION app.accept_invitation(
    p_token_hash     text,
    p_hashed_password text
)
RETURNS TABLE(user_id uuid, tenant_id uuid, tenant_role text)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_invite  invitations%ROWTYPE;
    v_new_user_id UUID;
BEGIN
    -- 1. Lock the invitation row to prevent concurrent acceptance
    SELECT * INTO v_invite
    FROM   invitations
    WHERE  token_hash = p_token_hash
      AND  status     = 'pending'
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'invalid_or_used_invitation' USING ERRCODE = 'P0001';
    END IF;

    -- 2. Check expiry
    IF v_invite.expires_at < now() THEN
        UPDATE invitations SET status = 'expired' WHERE id = v_invite.id;
        RAISE EXCEPTION 'invitation_expired' USING ERRCODE = 'P0002';
    END IF;

    -- 3. Guard against duplicate email within the same tenant
    IF EXISTS (
        SELECT 1 FROM users u
        WHERE  u.email     = v_invite.email
          AND  u.tenant_id = v_invite.tenant_id
    ) THEN
        RAISE EXCEPTION 'user_already_exists' USING ERRCODE = 'P0003';
    END IF;

    -- 4. Create the user
    INSERT INTO users (id, email, hashed_password, tenant_id, tenant_role, tenant_name)
    SELECT gen_random_uuid(),
           v_invite.email,
           p_hashed_password,
           v_invite.tenant_id,
           v_invite.tenant_role,
           -- Derive tenant_name from the inviting user's record
           (SELECT u.tenant_name FROM users u WHERE u.id = v_invite.invited_by LIMIT 1)
    RETURNING id INTO v_new_user_id;

    -- 5. Mark invitation accepted
    UPDATE invitations
    SET    status      = 'accepted',
           accepted_at = now()
    WHERE  id          = v_invite.id;

    RETURN QUERY
        SELECT v_new_user_id, v_invite.tenant_id, v_invite.tenant_role::text;
END;
$$;

REVOKE ALL ON FUNCTION app.accept_invitation(text, text) FROM PUBLIC;
GRANT  EXECUTE ON FUNCTION app.accept_invitation(text, text) TO fastapi_user;
