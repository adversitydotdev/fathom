"""Restore reports policy and procedure bodies it cannot load."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from fathom.kernel import bundles, ids
from fathom.operations.restore import RestoreService, Snapshot
from fathom.persistence.memory import MemoryBlobs, MemoryStore
from fathom.renderer.snapshot import BODY_SUFFIX
from tests.conftest import STAMP

ENV = {"spec_version": "0.3.0", "created": STAMP, "modified": STAMP}
POLICY_ID = "policy--com.example.access"
PROCEDURE_ID = "procedure--com.example.review"


def policy(uri: str, digest: str):
    return bundles.parse_object(
        {
            "type": "policy",
            "id": POLICY_ID,
            **ENV,
            "name": "Access",
            "status": "adopted",
            "owner_ref": "party--com.example.owner",
            "adopted": "2026-01-01",
            "resource": {
                "uri": uri,
                "media_type": "text/markdown",
                "digest": {"algorithm": "sha-256", "value": digest},
            },
        }
    )


def procedure(uri: str, digest: str):
    return bundles.parse_object(
        {
            "type": "procedure",
            "id": PROCEDURE_ID,
            **ENV,
            "name": "Review",
            "status": "adopted",
            "owner_ref": "party--com.example.owner",
            "adopted": "2026-01-01",
            "resource": {
                "uri": uri,
                "media_type": "text/markdown",
                "digest": {"algorithm": "sha-256", "value": digest},
            },
        }
    )


def restore_service() -> RestoreService:
    return RestoreService(
        MemoryStore(),
        MemoryBlobs(),
        authorizer=AsyncMock(),
        jobs=AsyncMock(),
        library=AsyncMock(),
        fetcher=AsyncMock(),
        git=AsyncMock(),
    )


def write_snapshot(root: Path, obj, *, body: bytes | None = None) -> Snapshot:
    root.mkdir(parents=True)
    (root / "bundle.yaml").write_text(
        bundles.dump_yaml(
            {
                "type": "bundle",
                "id": "bundle--com.example",
                **ENV,
                "name": "Example",
                "version": STAMP,
            }
        )
    )
    kind, remainder = ids.split(obj.id)
    path = root / kind / f"{remainder}.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(bundles.dump_yaml(obj.body()))
    if body is not None:
        (root / kind / f"{remainder}{BODY_SUFFIX}").write_bytes(body)
    return Snapshot({}, [obj], root, {})


@pytest.mark.parametrize("factory", [policy, procedure])
def test_restore_reports_missing_body(factory, tmp_path: Path):
    digest = bundles.digest(b"# doc")
    obj = factory("policy/nowhere.md", digest)
    snapshot = write_snapshot(tmp_path / "snap", obj)
    missing = asyncio.run(restore_service()._bytes(snapshot, [obj]))
    assert missing == [{"id": obj.id, "reason": "missing"}]


@pytest.mark.parametrize("factory", [policy, procedure])
def test_restore_reports_escaping_uri(factory, tmp_path: Path):
    digest = bundles.digest(b"secret")
    obj = factory("../outside/secret.md", digest)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.md").write_bytes(b"secret")
    snapshot = write_snapshot(tmp_path / "snap", obj)
    missing = asyncio.run(restore_service()._bytes(snapshot, [obj]))
    assert missing == [{"id": obj.id, "reason": "escapes-root"}]


@pytest.mark.parametrize("factory", [policy, procedure])
def test_restore_reports_digest_mismatch(factory, tmp_path: Path):
    digest = bundles.digest(b"# expected")
    obj = factory("policy/doc.md", digest)
    snapshot = write_snapshot(tmp_path / "snap", obj, body=b"# different")
    missing = asyncio.run(restore_service()._bytes(snapshot, [obj]))
    assert missing == [{"id": obj.id, "reason": "digest-mismatch"}]


def test_beside_body_still_loads_when_uri_escapes(tmp_path: Path):
    digest = bundles.digest(b"# portable")
    obj = policy("../outside/secret.md", digest)
    snapshot = write_snapshot(tmp_path / "snap", obj, body=b"# portable")
    missing = asyncio.run(restore_service()._bytes(snapshot, [obj]))
    assert missing == []
