"""OIDC handshake state: shared across store instances, single-use consume, expiry."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from fathom.auth.oidc import OidcStateStore, PostgresOidcStateStore
from fathom.errors import Unauthenticated
from tests.conftest import DATABASE_URL, SCHEMAS, postgres_store, services_available

pytestmark = pytest.mark.skipif(
    not services_available(), reason="the compose stack is not running (docker compose up -d)"
)

T0 = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


def test_memory_double_consume_fails():
    store = OidcStateStore(clock=lambda: T0)

    async def scenario() -> None:
        state, _ = await store.issue("okta")
        await store.consume(state, "okta")
        with pytest.raises(Unauthenticated, match="missing or invalid"):
            await store.consume(state, "okta")

    asyncio.run(scenario())


def test_memory_expired_state_fails():
    current = [T0]
    store = OidcStateStore(clock=lambda: current[0], ttl=timedelta(minutes=10))

    async def scenario() -> str:
        state, _ = await store.issue("okta")
        current[0] = T0 + timedelta(minutes=11)
        with pytest.raises(Unauthenticated, match="timed out"):
            await store.consume(state, "okta")
        return state

    asyncio.run(scenario())


def test_postgres_issue_on_one_instance_consume_on_another():
    pg = postgres_store()
    first = PostgresOidcStateStore(pg.engine, clock=lambda: T0)
    second = PostgresOidcStateStore(pg.engine, clock=lambda: T0)

    async def scenario() -> None:
        state, pending = await first.issue("okta", "/home")
        consumed = await second.consume(state, "okta")
        assert consumed.code_verifier == pending.code_verifier
        assert consumed.nonce == pending.nonce
        assert consumed.redirect_to == "/home"

    asyncio.run(scenario())


def test_postgres_double_consume_fails():
    pg = postgres_store()
    store = PostgresOidcStateStore(pg.engine, clock=lambda: T0)

    async def scenario() -> None:
        state, _ = await store.issue("google")
        await store.consume(state, "google")
        with pytest.raises(Unauthenticated, match="missing or invalid"):
            await store.consume(state, "google")

    asyncio.run(scenario())


def test_postgres_expired_state_fails():
    pg = postgres_store()
    issued = PostgresOidcStateStore(pg.engine, clock=lambda: T0)
    late = PostgresOidcStateStore(pg.engine, clock=lambda: T0 + timedelta(minutes=11))

    async def scenario() -> str:
        state, _ = await issued.issue("okta")
        return state

    state = asyncio.run(scenario())
    with pytest.raises(Unauthenticated, match="timed out"):
        asyncio.run(late.consume(state, "okta"))


def test_migrations_include_oidc_pending_auth():
    import uuid

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from fathom.persistence.postgres import async_url

    schema = f"test_{uuid.uuid4().hex[:12]}"
    SCHEMAS.append(schema)
    url = async_url(DATABASE_URL)

    async def create() -> None:
        engine = create_async_engine(url)
        async with engine.begin() as conn:
            await conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        await engine.dispose()

    asyncio.run(create())
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    config.set_main_option("schema", schema)
    command.upgrade(config, "head")

    async def table_exists() -> bool:
        engine = create_async_engine(url)
        async with engine.connect() as conn:
            await conn.execute(text(f'SET search_path TO "{schema}"'))
            row = await conn.execute(
                text(
                    "SELECT 1 FROM information_schema.tables "
                    "WHERE table_schema = current_schema() AND table_name = 'oidc_pending_auth'"
                )
            )
            found = row.first() is not None
        await engine.dispose()
        return found

    assert asyncio.run(table_exists())
