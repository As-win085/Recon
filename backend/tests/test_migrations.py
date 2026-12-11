"""Task 4: database migration and constraint verification."""

from pathlib import Path

import pytest
from sqlalchemy import text


async def test_alembic_head_is_phase7(session):
    result = await session.execute(text("SELECT version_num FROM alembic_version"))
    versions = [row[0] for row in result.all()]
    assert versions == ["006_agent_registration"]


async def test_unique_version_constraint_exists(session):
    result = await session.execute(
        text(
            "SELECT conname FROM pg_constraint "
            "WHERE conrelid = 'policy_versions'::regclass "
            "AND contype = 'u'"
        )
    )
    names = {row[0] for row in result.all()}
    assert "uq_policy_version_number" in names


async def test_version_fk_to_policies_exists(session):
    result = await session.execute(
        text(
            "SELECT confrelid::regclass::text "
            "FROM pg_constraint "
            "WHERE conrelid = 'policy_versions'::regclass "
            "AND contype = 'f'"
        )
    )
    targets = {row[0] for row in result.all()}
    assert "policies" in targets


async def test_workspace_tables_exist(session):
    result = await session.execute(
        text(
            "SELECT tablename FROM pg_tables "
            "WHERE schemaname = 'public' "
            "AND tablename IN ('workspaces', 'workspace_members', "
            "'repositories', 'repository_commits')"
        )
    )
    tables = {row[0] for row in result.all()}
    assert tables == {
        "workspaces",
        "workspace_members",
        "repositories",
        "repository_commits",
    }


async def test_immutability_trigger_exists(session):
    result = await session.execute(
        text(
            "SELECT tgname FROM pg_trigger "
            "WHERE tgrelid = 'policy_versions'::regclass "
            "AND NOT tgisinternal"
        )
    )
    names = {row[0] for row in result.all()}
    assert "trg_policy_version_immutable" in names


def test_migration_004_does_not_create_workspace_tables():
    migration = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "004_policy_foundation.py"
    )
    sql = migration.read_text(encoding="utf-8")
    assert 'create_table(\n            "workspaces"' not in sql
    assert 'create_table(\n            "workspace_members"' not in sql
    assert 'create_table(\n            "repositories"' not in sql
