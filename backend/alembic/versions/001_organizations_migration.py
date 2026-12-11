"""Phase 6.1: Base schema, organizations, and organization scoping.

This migration is written defensively so it can run against either:

* a **fresh** database (the pre-Phase-6 knowledge/audit tables are created
  here), or
* an **existing** Phase 6 database that already contains them.

It creates:
1. ``organizations`` (including creator/is_active used by the ORM model)
2. the pre-existing ``knowledge_documents`` / ``knowledge_chunks`` /
   ``guardrail_audit_logs`` tables when absent
3. ``organization_members`` (the user FK is added in 002 once ``users`` exists)
4. ``organization_id`` scoping columns and indexes
5. the default Northwind organisation used for legacy demo data

Revision ID: 001_organizations_migration
Revises: None
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "001_organizations_migration"
down_revision = None
branch_labels = None
depends_on = None


NORTHWIND_ORG_ID = "00000000-0000-0000-0000-000000000001"


def _existing(inspector, table: str) -> set[str]:
    if not inspector.has_table(table):
        return set()
    return {col["name"] for col in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()

    # pgvector is required by the embedding column on knowledge_chunks.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    inspector = sa.inspect(bind)
    has_docs = inspector.has_table("knowledge_documents")
    has_chunks = inspector.has_table("knowledge_chunks")
    has_audit = inspector.has_table("guardrail_audit_logs")
    has_orgs = inspector.has_table("organizations")
    has_members = inspector.has_table("organization_members")

    # ── Pre-Phase-6 knowledge tables (fresh database) ─────────────────────
    if not has_docs:
        op.create_table(
            "knowledge_documents",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("policy_id", sa.String(100), nullable=False),
            sa.Column("title", sa.String(200), nullable=False),
            sa.Column("department", sa.String(100), nullable=False),
            sa.Column("priority", sa.String(50), nullable=False),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("source_path", sa.String(500), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("checksum", sa.String(64), nullable=False),
            sa.Column("custom_metadata", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("policy_id"),
            sa.UniqueConstraint("checksum"),
        )
        op.create_index(
            "ix_knowledge_documents_policy_id", "knowledge_documents", ["policy_id"]
        )
        op.create_index(
            "ix_knowledge_documents_department", "knowledge_documents", ["department"]
        )

    if not has_chunks:
        # Imported lazily so offline/DB-less environments can still load the
        # module; the pgvector type is only needed for DDL generation.
        from pgvector.sqlalchemy import Vector

        op.create_table(
            "knowledge_chunks",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("document_id", sa.Uuid(), nullable=False),
            sa.Column("chunk_index", sa.Integer(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("embedding", Vector(1536), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.ForeignKeyConstraint(
                ["document_id"], ["knowledge_documents.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_knowledge_chunks_document_id", "knowledge_chunks", ["document_id"]
        )
        op.create_index(
            "ix_knowledge_chunks_chunk_index", "knowledge_chunks", ["chunk_index"]
        )

    if not has_audit:
        op.create_table(
            "guardrail_audit_logs",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("request_id", sa.Uuid(), nullable=False),
            sa.Column("actor", sa.String(255), nullable=True),
            sa.Column("input_message", sa.Text(), nullable=False),
            sa.Column("intent", sa.JSON(), nullable=False),
            sa.Column("decision", sa.String(30), nullable=False),
            sa.Column("reasons", sa.JSON(), nullable=False),
            sa.Column("matched_policies", sa.JSON(), nullable=False),
            sa.Column("explanation", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_guardrail_audit_logs_decision",
            "guardrail_audit_logs",
            ["decision"],
        )

    # ── Organizations ─────────────────────────────────────────────────────
    if not has_orgs:
        op.create_table(
            "organizations",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("creator_id", sa.Uuid(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False,
                      server_default="true"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("name"),
        )

    # ── Organization members (user FK added in 002) ───────────────────────
    if not has_members:
        op.create_table(
            "organization_members",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("organization_id", sa.Uuid(), nullable=False),
            sa.Column("user_id", sa.Uuid(), nullable=False),
            sa.Column("role", sa.String(50), nullable=False,
                      server_default="member"),
            sa.Column("status", sa.String(20), nullable=False,
                      server_default="active"),
            sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False,
                      server_default=sa.text("now()")),
            sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(
                ["organization_id"], ["organizations.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_organization_members_organization_id",
            "organization_members",
            ["organization_id"],
        )
        op.create_index(
            "ix_organization_members_user_id",
            "organization_members",
            ["user_id"],
        )
        op.create_index(
            "ix_organization_members_organization_role",
            "organization_members",
            ["organization_id", "role"],
        )

    # ── Organization scoping columns ──────────────────────────────────────
    # Refresh the inspector so tables created above are visible.
    inspector = sa.inspect(bind)
    for table in ("knowledge_documents", "knowledge_chunks", "guardrail_audit_logs"):
        columns = _existing(inspector, table)
        if not columns:
            continue
        if "organization_id" not in columns:
            op.add_column(
                table,
                sa.Column("organization_id", sa.Uuid(), nullable=True),
            )
            op.create_foreign_key(
                f"fk_{table}_organization_id",
                table,
                "organizations",
                ["organization_id"],
                ["id"],
                ondelete="CASCADE" if table != "guardrail_audit_logs" else "SET NULL",
            )
        index_name = f"ix_{table}_organization_id"
        if index_name not in {ix["name"] for ix in inspector.get_indexes(table)}:
            op.create_index(index_name, table, ["organization_id"])

    # ── Default Northwind organisation for legacy data ────────────────────
    op.execute(
        sa.text(
            "INSERT INTO organizations (id, name, description, is_active) "
            "VALUES (CAST(:id AS uuid), 'Northwind', "
            "'Default organization for existing Recon demo data', true) "
            "ON CONFLICT (id) DO NOTHING"
        ).bindparams(id=NORTHWIND_ORG_ID)
    )
    for table in ("knowledge_documents", "knowledge_chunks", "guardrail_audit_logs"):
        if inspector.has_table(table):
            op.execute(
                sa.text(
                    f"UPDATE {table} SET organization_id = CAST(:org_id AS uuid) "
                    "WHERE organization_id IS NULL"
                ).bindparams(org_id=NORTHWIND_ORG_ID)
            )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    for table in ("guardrail_audit_logs", "knowledge_chunks", "knowledge_documents"):
        if inspector.has_table(table) and "organization_id" in _existing(
            inspector, table
        ):
            index_name = f"ix_{table}_organization_id"
            if index_name in {ix["name"] for ix in inspector.get_indexes(table)}:
                op.drop_index(index_name, table_name=table)
            op.drop_column(table, "organization_id")

    if inspector.has_table("organization_members"):
        op.drop_table("organization_members")
    if inspector.has_table("organizations"):
        op.drop_table("organizations")
    # The pre-Phase-6 knowledge/audit tables are left in place: they pre-date
    # this migration in a Phase 6 database and dropping them would destroy data.
