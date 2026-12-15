"""T008: owner binding migration on a dedicated disposable PostgreSQL database."""

import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _migration_database_url() -> str:
    url = os.environ.get("TEST_MIGRATION_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_MIGRATION_DATABASE_URL is required")
    parsed = urlparse(url)
    if (
        parsed.hostname is not None
        or parse_qs(parsed.query).get("host") != ["/tmp"]
        or parse_qs(parsed.query).get("port") != ["55432"]
        or not parsed.path.lstrip("/").startswith("smartbooking_migration_test_")
    ):
        raise ValueError("Refusing migration test outside a local disposable database")
    return url


def _alembic(url: str, command: str, target: str, *, succeeds: bool = True) -> str:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", command, target],
        cwd=BACKEND_ROOT,
        env={**os.environ, "DATABASE_URL": url},
        capture_output=True,
        text=True,
    )
    if succeeds:
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0
    return result.stderr


@pytest.mark.asyncio
async def test_existing_business_phone_id_moves_to_owner_and_downgrades_without_loss():
    url = _migration_database_url()
    _alembic(url, "upgrade", "ca0200000001")
    engine = create_async_engine(url.replace("postgresql://", "postgresql+asyncpg://", 1))
    try:
        nonce = uuid4().hex
        async with engine.begin() as connection:
            owner_id = (await connection.execute(text(
                "INSERT INTO owners (email, hashed_password, email_verified, is_active) "
                "VALUES (:email, 'test-hash', true, true) RETURNING id"
            ), {"email": f"migration-{nonce}@example.test"})).scalar_one()
            anchor_id = (await connection.execute(text(
                "INSERT INTO businesses (name, phone_number, owner_id, is_active, "
                "whatsapp_phone_number_id, waba_id) "
                "VALUES ('Consulta principal', '8095551001', :owner_id, true, :phone_id, :waba_id) "
                "RETURNING id"
            ), {"owner_id": owner_id, "phone_id": "1180291398493188", "waba_id": "2183193562429781"})).scalar_one()
            second_id = (await connection.execute(text(
                "INSERT INTO businesses (name, phone_number, owner_id, is_active) "
                "VALUES ('Otra sede', '8095551002', :owner_id, true) RETURNING id"
            ), {"owner_id": owner_id})).scalar_one()

        _alembic(url, "upgrade", "head")
        async with engine.connect() as connection:
            binding = (await connection.execute(text(
                "SELECT owner_id, phone_number_id, waba_id, anchor_business_id, version "
                "FROM owner_whatsapp_bindings WHERE owner_id = :owner_id"
            ), {"owner_id": owner_id})).one()
        assert tuple(binding) == (
            owner_id, "1180291398493188", "2183193562429781", anchor_id, 1
        )

        _alembic(url, "downgrade", "ca0200000001")
        async with engine.connect() as connection:
            legacy = (await connection.execute(text(
                "SELECT whatsapp_phone_number_id, waba_id FROM businesses WHERE id = :id"
            ), {"id": anchor_id})).one()
        assert tuple(legacy) == ("1180291398493188", "2183193562429781")

        async with engine.begin() as connection:
            await connection.execute(text(
                "UPDATE businesses SET whatsapp_phone_number_id = :phone_id "
                "WHERE id = :id"
            ), {"phone_id": "1180291398493189", "id": second_id})
        error = _alembic(url, "upgrade", "head", succeeds=False)
        assert "multiple WhatsApp phone IDs" in error
        async with engine.begin() as connection:
            await connection.execute(text(
                "UPDATE businesses SET whatsapp_phone_number_id = NULL WHERE id = :id"
            ), {"id": second_id})
        _alembic(url, "upgrade", "head")
    finally:
        await engine.dispose()
