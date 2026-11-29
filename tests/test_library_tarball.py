"""Library from a pinned tarball (issue #26): COMMIT file, digest check, env wiring."""

import asyncio
import hashlib
import io
import tarfile
from pathlib import Path

import pytest

from fathom.adapters.fetch import UrlFetcher
from fathom.adapters.library import GitLibrary, TarballLibrary
from fathom.main import build_from_env
from tests.conftest import library_objects, write_library


def pack_library_tarball(
    tmp_path: Path, *, commit: str = "c0ffee", version: str = "0.1.0"
) -> bytes:
    root = tmp_path / "repo"
    root.mkdir()
    write_library(root / "library", library_objects(), version=version)
    (root / "COMMIT").write_text(commit + "\n", encoding="utf-8")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                tar.add(path, arcname=str(path.relative_to(root)), recursive=False)
    return buffer.getvalue()


@pytest.fixture
def library_tarball(tmp_path: Path) -> tuple[Path, bytes, str]:
    content = pack_library_tarball(tmp_path)
    path = tmp_path / "ogrl-library.tar.gz"
    path.write_bytes(content)
    return path, content, hashlib.sha256(content).hexdigest()


def test_tarball_library_records_commit_and_version(library_tarball):
    path, content, digest = library_tarball
    source = TarballLibrary(str(path), digest, UrlFetcher())
    revision = asyncio.run(source.checkout(None, None))
    assert revision.commit == "c0ffee"
    assert revision.version == "0.1.0"
    assert (revision.root / "bundle.yaml").is_file()


def test_tarball_refuses_digest_mismatch(library_tarball):
    path, _, digest = library_tarball
    source = TarballLibrary(str(path), "0" * 64, UrlFetcher())
    with pytest.raises(ValueError, match="digest"):
        asyncio.run(source.checkout(None, None))


def test_tarball_refuses_wrong_commit(library_tarball):
    path, _, digest = library_tarball
    source = TarballLibrary(str(path), digest, UrlFetcher())
    with pytest.raises(ValueError, match="commit"):
        asyncio.run(source.checkout(None, "deadbeef"))


def test_build_from_env_prefers_tarball_over_git_repo(library_tarball):
    path, _, digest = library_tarball
    c = build_from_env(
        {
            "FATHOM_LIBRARY_URI": f"https://example.invalid/{path.name}",
            "FATHOM_LIBRARY_SHA256": digest,
            "FATHOM_LIBRARY_REPO": "https://github.com/example/ignored.git",
        }
    )
    assert isinstance(c.library._source, TarballLibrary)


def test_build_from_env_uri_requires_digest():
    with pytest.raises(ValueError, match="FATHOM_LIBRARY_SHA256"):
        build_from_env({"FATHOM_LIBRARY_URI": "https://example.invalid/lib.tar.gz"})


def test_build_from_env_git_repo_when_no_uri():
    c = build_from_env({"FATHOM_LIBRARY_REPO": "https://github.com/adversitydotdev/ogrl-library"})
    assert isinstance(c.library._source, GitLibrary)
