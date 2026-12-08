"""Versioned model settings with one active row and least-privilege grants."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "runtime_config_versions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False, unique=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("settings", postgresql.JSONB(), nullable=False),
        sa.Column("change_note", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Uuid()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "restored_from_version",
            sa.Integer(),
            sa.ForeignKey("runtime_config_versions.version", ondelete="RESTRICT"),
        ),
        sa.CheckConstraint("version >= 1", name="version_positive"),
        sa.CheckConstraint("jsonb_typeof(settings) = 'object'", name="settings_object"),
        sa.CheckConstraint(
            "restored_from_version < version", name="restore_source_precedes_version"
        ),
    )
    op.create_index(
        "uq_runtime_config_versions_one_active",
        "runtime_config_versions",
        ["is_active"],
        unique=True,
        postgresql_where=sa.text("is_active"),
    )
    op.execute("GRANT SELECT, INSERT ON runtime_config_versions TO aiops_runtime")
    op.execute("GRANT UPDATE (is_active) ON runtime_config_versions TO aiops_runtime")


def downgrade() -> None:
    op.drop_table("runtime_config_versions")
