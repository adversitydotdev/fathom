"""Check an integration archive the way a Fathom deployment would install it.

    python -m fathom.integrations.check ARCHIVE [--library DIR]

Installs ARCHIVE into an in-memory Fathom, then enables every test template.
Install runs the manifest checks (RFC 0005 section 4, RFC 0006, RFC 0007);
enabling a template validates the test it creates (RFC 0001), including that
its `control_ref` and `fulfills_ref` resolve. Pass `--library` with the
`library/` directory of an ogrl-library checkout so those refs can resolve.
Exits non-zero and prints each failure when anything is rejected.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import sys
from collections.abc import Iterable
from pathlib import Path

from fathom import container
from fathom.access import ActorKind, Principal, Role
from fathom.errors import FathomError
from fathom.kernel import bundles
from fathom.kernel.models import Envelope
from fathom.operations.integrations import TemplateEnable
from fathom.persistence.memory import MemoryStore

CHECKER = Principal(
    "party--fathom-check", "organization", ActorKind.PERSON, frozenset({Role.ADMINISTRATOR})
)


class _NoAuth:
    async def authenticate(self, credentials):
        del credentials
        return None


def _describe(exc: BaseException) -> str:
    if isinstance(exc, FathomError):
        details = [f"{e.pointer}: {e.detail}" for e in getattr(exc, "errors", None) or []]
        return "; ".join([str(exc), *details]) if details else str(exc)
    return f"{type(exc).__name__}: {exc}"


async def check(archive: bytes, library: Iterable[Envelope] = ()) -> list[str]:
    """Every reason Fathom would reject `archive` or one of its templates; empty when none."""
    c = container.build(
        authenticator=_NoAuth(),
        store=MemoryStore(library=library),
        allow_local_integrations=True,
    )
    queued = await c.integrations.install(
        CHECKER, upload=archive, expected=hashlib.sha256(archive).hexdigest()
    )
    job = await c.jobs.get(CHECKER, queued.id)
    if job.status != "succeeded":
        return [f"install: {getattr(job.error, 'detail', None) or job.error}"]
    integration_id = job.report["id"]
    package = c.integrations.package(integration_id)
    failures = []
    for template in package.manifest.templates:
        try:
            await c.integrations.enable_template(
                CHECKER, integration_id, template.name, TemplateEnable()
            )
        except FathomError as exc:
            failures.append(f"template {template.name}: {_describe(exc)}")
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m fathom.integrations.check")
    parser.add_argument("archive", type=Path, help="the packed integration .tar.gz")
    parser.add_argument(
        "--library",
        type=Path,
        help="ogrl-library `library/` directory that template refs resolve against",
    )
    args = parser.parse_args(argv)
    library = bundles.read_directory(args.library)[1] if args.library else []
    failures = asyncio.run(check(args.archive.read_bytes(), library))
    for failure in failures:
        print(f"error: {failure}", file=sys.stderr)
    if not failures:
        print(f"ok: {args.archive.name} installs and every template enables")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
