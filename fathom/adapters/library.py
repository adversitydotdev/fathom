"""Library revisions (RFC 0002 section 3): the files under `library/` at one commit."""

import asyncio
import hashlib
import shutil
import tempfile
from pathlib import Path

from fathom.errors import Invalid
from fathom.kernel.bundles import BundleError, load_text, read_manifest
from fathom.operations.restore import ARCHIVE_SUFFIXES, extract_archive
from fathom.operations.sources import Fetcher, LibraryRelease, LibraryRevision, release_key

# Tag forms a version resolves through, most specific first (see GitLibrary.checkout).
TAG_PREFIXES = ("library-v", "v", "")


def releases_from_tags(refs: dict[str, str]) -> list[LibraryRelease]:
    """Releases from `tag -> commit`, newest first; one per version, preferring `library-v`."""
    found: dict[str, LibraryRelease] = {}
    for prefix in reversed(TAG_PREFIXES):  # later (more specific) prefixes win
        for tag, commit in refs.items():
            if not tag.startswith(prefix):
                continue
            version = tag[len(prefix) :]
            if release_key(version) is not None:
                found[version] = LibraryRelease(version, tag, commit)
    return sorted(found.values(), key=lambda r: release_key(r.version), reverse=True)


def _version_of(root: Path) -> str:
    try:
        manifest = read_manifest(load_text((root / "bundle.yaml").read_bytes()))
    except (OSError, BundleError) as exc:
        raise ValueError(f"no readable library manifest in {root}: {exc}") from exc
    return str(manifest.get("version", ""))


def _read_commit_file(repo_root: Path) -> str:
    """The git commit recorded at the repository root of a library tarball.

    Packagers place a single-line `COMMIT` file beside the `library/` tree.
    """
    path = repo_root / "COMMIT"
    try:
        commit = path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise ValueError(f"library tarball has no readable COMMIT file at {path}: {exc}") from exc
    if not commit:
        raise ValueError("library tarball COMMIT file is empty")
    return commit


def _commit_repo_root(library_root: Path, extract_into: Path) -> Path:
    for root in (library_root, library_root.parent, extract_into):
        if (root / "COMMIT").is_file():
            return root
    raise ValueError("library tarball has no COMMIT file at its repository root")


class TarballLibrary:
    """A pinned `.tar.gz` of the ogrl-library repository at one commit.

    The archive holds a `COMMIT` file at its root and a `library/` tree (or a
    top-level bundle that is already the library tree). The SHA-256 of the
    tarball bytes is checked on every checkout. A pull that names a different
    version or commit is refused.
    """

    def __init__(self, uri: str, digest: str, fetcher: Fetcher) -> None:
        lowered = uri.lower()
        if not any(lowered.endswith(suffix) for suffix in ARCHIVE_SUFFIXES):
            raise ValueError("FATHOM_LIBRARY_URI must name a .tar.gz or .tgz archive")
        expected = digest.strip().lower()
        if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
            raise ValueError("FATHOM_LIBRARY_SHA256 must be a 64-character hex digest")
        self._uri = uri
        self._digest = expected
        self._fetcher = fetcher
        self._checkouts: list[Path] = []
        self._commit: str | None = None
        self._version: str | None = None
        self._root: Path | None = None

    async def _materialize(self) -> None:
        if self._root is not None:
            return
        content = await self._fetcher.fetch(self._uri)
        actual = hashlib.sha256(content).hexdigest()
        if actual != self._digest:
            raise ValueError(
                f"library tarball digest is {actual}, not the configured {self._digest}"
            )
        target = Path(tempfile.mkdtemp(prefix="ogrl-library-tar-"))
        self._checkouts.append(target)
        try:
            library_root = extract_archive(content, target)
        except Invalid as exc:
            raise ValueError(str(exc)) from exc
        self._root = library_root
        self._commit = _read_commit_file(_commit_repo_root(library_root, target))
        self._version = _version_of(library_root)

    async def checkout(self, version: str | None, commit: str | None) -> LibraryRevision:
        await self._materialize()
        assert self._root is not None and self._commit is not None and self._version is not None
        if version and version != self._version:
            raise ValueError(f"this deployment holds library {self._version}, not {version}")
        if commit and commit != self._commit:
            raise ValueError(f"this deployment's library tarball is not at commit {commit}")
        return LibraryRevision(self._root, self._version, self._commit)

    async def releases(self) -> list[LibraryRelease]:
        await self._materialize()
        assert self._version is not None
        return [LibraryRelease(self._version, None, self._commit)]

    def cleanup(self) -> None:
        for path in self._checkouts:
            shutil.rmtree(path, ignore_errors=True)
        self._checkouts.clear()
        self._root = None
        self._commit = None
        self._version = None


class DirectoryLibrary:
    """A library directory on disk, such as this repository's `library/`.

    It holds one revision. A pull that names a different version or any
    commit is refused rather than served the wrong content.
    """

    def __init__(self, root: Path, commit: str | None = None) -> None:
        self._root = root
        self._commit = commit

    async def checkout(self, version: str | None, commit: str | None) -> LibraryRevision:
        held = _version_of(self._root)
        if version and version != held:
            raise ValueError(f"this deployment holds library {held}, not {version}")
        if commit and commit != self._commit:
            raise ValueError(f"this deployment's library directory is not at commit {commit}")
        return LibraryRevision(self._root, held, self._commit)

    async def releases(self) -> list[LibraryRelease]:
        return [LibraryRelease(_version_of(self._root), None, self._commit)]


class GitLibrary:
    """A git repository of this project. `version` resolves through a tag.

    The tag is `library-v{version}`, `v{version}`, or bare `{version}`. `commit` is any revision
    git can name. The checkout is a temporary worktree of the `library/` tree.
    """

    def __init__(self, repository: str, subdir: str = "library") -> None:
        self._repository = repository
        self._subdir = subdir
        self._checkouts: list[Path] = []

    async def _git(self, *args: str, cwd: Path | None = None) -> str:
        process = await asyncio.create_subprocess_exec(
            "git", *args, cwd=cwd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        out, err = await process.communicate()
        if process.returncode != 0:
            raise ValueError(err.decode(errors="replace").strip() or f"git {args[0]} failed")
        return out.decode().strip()

    async def releases(self) -> list[LibraryRelease]:
        """Version tags on the remote, without cloning (`git ls-remote`)."""
        out = await self._git("ls-remote", "--tags", "--refs", self._repository)
        refs = {}
        for line in out.splitlines():
            commit, _, ref = line.partition("\t")
            refs[ref.removeprefix("refs/tags/")] = commit
        return releases_from_tags(refs)

    async def checkout(self, version: str | None, commit: str | None) -> LibraryRevision:
        target = Path(tempfile.mkdtemp(prefix="ogrl-library-"))
        self._checkouts.append(target)
        await self._git("clone", "--quiet", "--no-checkout", self._repository, str(target))
        revision = commit
        if revision is None and version:
            for tag in (f"{prefix}{version}" for prefix in TAG_PREFIXES):
                try:
                    revision = await self._git("rev-parse", f"{tag}^{{commit}}", cwd=target)
                    break
                except ValueError:
                    continue
            if revision is None:
                raise ValueError(f"no tag names library version {version}")
        revision = await self._git("rev-parse", revision or "HEAD", cwd=target)
        await self._git("checkout", "--quiet", revision, "--", self._subdir, cwd=target)
        root = target / self._subdir
        held = _version_of(root)
        if version and held != version:
            raise ValueError(f"commit {revision} holds library {held}, not {version}")
        return LibraryRevision(root, held, revision)

    def cleanup(self) -> None:
        for path in self._checkouts:
            shutil.rmtree(path, ignore_errors=True)
        self._checkouts.clear()
