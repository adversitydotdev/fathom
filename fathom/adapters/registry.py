"""The integration registry (RFC 0005 section 4): `index/{id}.yaml` in a git repository."""

import asyncio
import shutil
import tempfile
import time
from pathlib import Path

import yaml

from fathom.operations.sources import RegistryIntegration, RegistryRevision, RegistryVersion

DEFAULT_REGISTRY = "https://github.com/adversitydotdev/fathom-integrations"


def read_index(root: Path, commit: str | None = None) -> RegistryRevision:
    """Every `index/*.yaml` under `root`. Raises ValueError on a malformed file."""
    integrations = []
    for path in sorted((root / "index").glob("*.yaml")):
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            integrations.append(
                RegistryIntegration(
                    id=raw["id"],
                    name=raw["name"],
                    publisher=raw["publisher"],
                    description=raw.get("description"),
                    repository=raw.get("repository"),
                    versions=tuple(
                        RegistryVersion(
                            version=str(v["version"]),
                            url=v["url"],
                            digest=v["digest"],
                            library=v.get("library"),
                            published=str(v["published"]) if v.get("published") else None,
                        )
                        for v in raw.get("versions") or []
                    ),
                )
            )
        except (OSError, yaml.YAMLError, KeyError, TypeError) as exc:
            raise ValueError(f"registry {path.name}: {exc}") from exc
    return RegistryRevision(commit=commit, integrations=tuple(integrations))


class DirectoryRegistry:
    """A registry checkout on disk; re-read on every call."""

    def __init__(self, root: Path, commit: str | None = None) -> None:
        self._root = root
        self._commit = commit

    async def read(self, refresh: bool = False) -> RegistryRevision:
        del refresh
        return await asyncio.to_thread(read_index, self._root, self._commit)


class GitRegistry:
    """A shallow clone of the registry's default branch, cached for `ttl` seconds."""

    def __init__(self, repository: str = DEFAULT_REGISTRY, ttl: float = 900) -> None:
        self._repository = repository
        self._ttl = ttl
        self._cached: tuple[float, RegistryRevision] | None = None
        self._lock = asyncio.Lock()

    async def _git(self, *args: str, cwd: Path | None = None) -> str:
        process = await asyncio.create_subprocess_exec(
            "git", *args, cwd=cwd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        out, err = await process.communicate()
        if process.returncode != 0:
            raise ValueError(err.decode(errors="replace").strip() or f"git {args[0]} failed")
        return out.decode().strip()

    async def read(self, refresh: bool = False) -> RegistryRevision:
        async with self._lock:
            if self._cached and not refresh and time.monotonic() - self._cached[0] < self._ttl:
                return self._cached[1]
            target = Path(tempfile.mkdtemp(prefix="fathom-registry-"))
            try:
                await self._git("clone", "--quiet", "--depth", "1", self._repository, str(target))
                commit = await self._git("rev-parse", "HEAD", cwd=target)
                revision = await asyncio.to_thread(read_index, target, commit)
            finally:
                shutil.rmtree(target, ignore_errors=True)
            self._cached = (time.monotonic(), revision)
            return revision
