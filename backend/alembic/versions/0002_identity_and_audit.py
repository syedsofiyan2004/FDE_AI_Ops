"""Local identity, transactional audit, and least-privilege runtime grants."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _id() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True)


def _timestamp(name: str, *, default: str | None = None) -> sa.Column[object]:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.text(default) if default else None,
    )


def upgrade() -> None:
    op.create_table(
        "users",
        _id(),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("disabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        _timestamp("created_at", default="now()"),
        sa.CheckConstraint("username ~ '^[a-z0-9][a-z0-9._-]{2,63}$'", name="username_format"),
    )
    op.create_table(
        "user_role_bundles",
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True
        ),
        sa.Column("bundle", sa.String(32), primary_key=True),
        sa.CheckConstraint(
            "bundle IN ('support_analyst', 'prompt_manager', 'auditor', 'administrator')",
            name="bundle_valid",
        ),
    )
    op.create_table(
        "sessions",
        _id(),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        _timestamp("created_at"),
        _timestamp("last_seen_at"),
        _timestamp("expires_at"),
        sa.CheckConstraint("last_seen_at >= created_at", name="last_seen_after_creation"),
        sa.CheckConstraint("expires_at > created_at", name="expiry_after_creation"),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.create_index("ix_sessions_expires_at", "sessions", ["expires_at"])
    op.create_table(
        "sign_in_windows",
        sa.Column("bucket", sa.String(64), primary_key=True),
        _timestamp("started_at"),
        sa.Column("failures", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.CheckConstraint("failures >= 0", name="failures_nonnegative"),
    )
    op.create_table(
        "audit_events",
        _id(),
        _timestamp("occurred_at", default="clock_timestamp()"),
        sa.Column("actor_id", sa.Uuid()),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("target_type", sa.String(32), nullable=False),
        sa.Column("target_id", sa.Uuid()),
        sa.Column("before", postgresql.JSONB()),
        sa.Column("after", postgresql.JSONB()),
        sa.Column("change_note", sa.Text()),
        sa.Column("trace_id", sa.String(32)),
    )
    op.create_index("ix_audit_events_occurred_at", "audit_events", ["occurred_at"])

    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'aiops_runtime') THEN
                CREATE ROLE aiops_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
                    NOREPLICATION NOBYPASSRLS NOINHERIT;
            END IF;
            IF EXISTS (
                SELECT FROM pg_roles
                WHERE rolname = 'aiops_runtime'
                    AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)
            ) OR EXISTS (
                SELECT FROM pg_auth_members JOIN pg_roles ON pg_auth_members.member = pg_roles.oid
                WHERE rolname = 'aiops_runtime'
            ) OR current_user = 'aiops_runtime' THEN
                RAISE EXCEPTION 'Runtime database role has unexpected privileges';
            END IF;
        END
        $$
    """)
    op.execute("GRANT USAGE ON SCHEMA public TO aiops_runtime")
    op.execute(
        "GRANT SELECT, INSERT ON users, audit_events, prompts, prompt_versions TO aiops_runtime"
    )
    op.execute("GRANT UPDATE (updated_at) ON prompts TO aiops_runtime")
    op.execute("GRANT UPDATE (status, activated_at) ON prompt_versions TO aiops_runtime")
    op.execute("GRANT SELECT, INSERT, DELETE ON sessions, user_role_bundles TO aiops_runtime")
    op.execute("GRANT UPDATE (last_seen_at) ON sessions TO aiops_runtime")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON sign_in_windows TO aiops_runtime")


def downgrade() -> None:
    op.execute("REVOKE ALL ON prompts, prompt_versions FROM aiops_runtime")
    op.execute("REVOKE UPDATE (updated_at) ON prompts FROM aiops_runtime")
    op.execute("REVOKE UPDATE (status, activated_at) ON prompt_versions FROM aiops_runtime")
    op.execute("REVOKE USAGE ON SCHEMA public FROM aiops_runtime")
    op.drop_table("audit_events")
    op.drop_table("sign_in_windows")
    op.drop_table("sessions")
    op.drop_table("user_role_bundles")
    op.drop_table("users")
    # Do not drop the cluster-wide role: another database may still be at this revision.
