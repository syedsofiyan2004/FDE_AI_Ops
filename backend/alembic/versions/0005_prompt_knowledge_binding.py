"""Optional knowledge binding on prompt versions (ADR-032).

Adds two nullable columns; existing versions stay unbound and are not rewritten. The runtime role's
table-level INSERT and SELECT on prompt_versions already cover new columns; it gains no UPDATE.
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("prompt_versions", sa.Column("knowledge_base_id", sa.Uuid()))
    op.add_column("prompt_versions", sa.Column("knowledge_strategy", sa.String(20)))
    op.create_foreign_key(
        "fk_prompt_versions_knowledge_base_id_knowledge_bases",
        "prompt_versions",
        "knowledge_bases",
        ["knowledge_base_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "knowledge_strategy_valid",
        "prompt_versions",
        "knowledge_strategy IN ('full_context', 'retrieval')",
    )
    op.create_check_constraint(
        "knowledge_binding_complete",
        "prompt_versions",
        "(knowledge_base_id IS NULL) = (knowledge_strategy IS NULL)",
    )


def downgrade() -> None:
    bound = op.get_bind().scalar(
        sa.text("SELECT count(*) FROM prompt_versions WHERE knowledge_base_id IS NOT NULL")
    )
    if bound:
        raise RuntimeError("Refusing to discard knowledge bindings recorded on prompt versions.")
    op.drop_constraint(op.f("ck_prompt_versions_knowledge_binding_complete"), "prompt_versions")
    op.drop_constraint(op.f("ck_prompt_versions_knowledge_strategy_valid"), "prompt_versions")
    op.drop_constraint(
        op.f("fk_prompt_versions_knowledge_base_id_knowledge_bases"), "prompt_versions"
    )
    op.drop_column("prompt_versions", "knowledge_strategy")
    op.drop_column("prompt_versions", "knowledge_base_id")
