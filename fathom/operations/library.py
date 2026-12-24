"""Library pull, RFC 0002 section 5.

A pull replaces the library projection with one revision, revokes library
ids the revision no longer has, and moves the pin, in one store operation. An
interrupted pull leaves the previous pin. Before it moves the pin, the job
computes every program's status at the old and the new revision on the same
evaluation date and reports what moved, including mapping reviews the pull
made stale and baseline requirements the publisher withdrew. With `dry_run`
the job computes the same report and stops before the store operation, so an
operator can preview a revision before pulling it.
"""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any

import ogrl_rs
from pydantic import BaseModel, model_validator

from fathom.access import Authorizer, Permission, Principal, require
from fathom.errors import FathomError, Invalid
from fathom.kernel import bundles
from fathom.kernel.graph import Graph
from fathom.kernel.models import Envelope, Mapping, MappingReview
from fathom.kernel.timeutil import now, utc
from fathom.operations.jobs import JobOutcome, JobService
from fathom.operations.objects import ObjectService
from fathom.operations.records import LIBRARY, Job, LibraryPin, Replacement
from fathom.operations.replacements import (
    LibraryReplacements,
    ReplacementApply,
    ReplacementResult,
    SkippedObject,
    parse_replacements,
    references,
    rewrite,
)
from fathom.operations.sources import LibraryRelease, LibrarySource, release_key
from fathom.operations.store import ObjectStore
from fathom.operations.types import SPECS


class LibraryPullRequest(BaseModel):
    """Provide `version` or `commit`. `dry_run` reports without pulling."""

    version: str | None = None
    commit: str | None = None
    dry_run: bool = False

    @model_validator(mode="after")
    def _one(self) -> "LibraryPullRequest":
        if not (self.version or self.commit):
            raise ValueError("provide version or commit")
        return self


def check_library(objects: list[Envelope]) -> None:
    """Every object is a library type, and the revision is a self-contained graph."""
    bodies = [o.body() for o in objects]
    rs_graph = ogrl_rs.OgrlGraph.from_objects(bodies, library_ids=[o.id for o in objects])
    diagnostics = rs_graph.check_all()
    if diagnostics:
        first = diagnostics[0]
        obj_id = first.get("object_id") or ""
        pointer = first.get("pointer") or ""
        detail = first.get("detail") or "invalid library object"
        raise Invalid(f"{obj_id}{pointer}: {detail}")


def with_library(current: Graph, library: list[Envelope]) -> Graph:
    """The current graph with its library projection replaced by `library`."""
    kept = [o for o in current.objects.values() if not current.is_library(o.id)]
    incoming = {o.id for o in library}
    gone = [
        o.model_copy(update={"revoked": True})
        for o in current.objects.values()
        if current.is_library(o.id) and o.id not in incoming
    ]
    objects = [*kept, *library, *gone]
    return Graph(objects, [*incoming, *(o.id for o in gone)], current.provider_ids)


class LibraryReleaseView(BaseModel):
    version: str
    tag: str | None = None
    commit: str | None = None
    current: bool = False  # the pinned version
    newer: bool = False  # published after the pinned version


class LibraryReleases(BaseModel):
    pinned: str | None = None
    data: list[LibraryReleaseView]


def projection_change(before: Graph, library: list[Envelope]) -> dict[str, list[str]]:
    """What replacing the library projection with `library` would add, replace, and revoke.

    `replaced` is every incoming id already held; `changed` is the subset whose body differs.
    """
    incoming = {o.id for o in library}
    held = {i for i in before.objects if before.is_library(i)}
    return {
        "added": sorted(incoming - held),
        "replaced": sorted(incoming & held),
        "changed": sorted(o.id for o in library if o.id in held and before.objects[o.id] != o),
        "revoked": sorted(i for i in held - incoming if not before.objects[i].is_revoked),
    }


def template_impact(
    templates: list[dict[str, Any]],
    before: Graph,
    after: Graph,
    replacements: list[Replacement],
) -> list[dict[str, Any]]:
    """Enabled integration templates whose library refs resolve differently after the pull,
    or not at all. A ref the revision renamed names its successor (`replaced_by`)."""
    table = {r.id: r for r in replacements}

    def resolves(graph: Graph, ref: str) -> bool:
        obj = graph.get(ref.split("#", 1)[0])
        return obj is not None and not obj.is_revoked

    impact = []
    for t in templates:
        refs = t["refs"].items()
        ok_before = all(resolves(before, ref) for _, ref in refs)
        ok_after = all(resolves(after, ref) for _, ref in refs)
        if ok_before and ok_after:
            continue
        broken = []
        for field, ref in refs:
            if not resolves(after, ref):
                entry = {"field": field, "id": ref}
                if ref.split("#", 1)[0] in table:
                    entry["replaced_by"] = table[ref.split("#", 1)[0]].replaced_by
                broken.append(entry)
        impact.append(
            {
                **{k: t[k] for k in ("integration", "name", "version", "template")},
                "before": ok_before,
                "after": ok_after,
                "unresolved": broken,
            }
        )
    return impact


def compare(before: Graph, after: Graph, at: datetime) -> dict:
    """What a revision moves, for every program, at one evaluation date."""
    after_lib = [
        o.body() for o in after.objects.values() if after.is_library(o.id) and not o.is_revoked
    ]
    diff = ogrl_rs.compare_library_revisions(
        [o.body() for o in before.objects.values()],
        after_lib,
        at,
        library_ids=before.library_ids,
        provider_ids=before.provider_ids,
    )
    moved = [
        {
            "program_id": p["program_id"],
            "controls": [
                {"control_id": c["id"], "before": c["before"], "after": c["after"]}
                for c in p.get("controls", [])
            ],
            "requirements": [
                {"requirement_id": r["id"], "before": r["before"], "after": r["after"]}
                for r in p.get("requirements", [])
            ],
        }
        for p in diff.get("programs", [])
    ]
    return {
        "at": at.isoformat(),
        "programs": moved,
        "stale_reviews": diff.get("stale_reviews", []),
        "withdrawn": diff.get("withdrawn", []),
    }


class LibraryService:
    def __init__(
        self,
        store: ObjectStore,
        authorizer: Authorizer,
        jobs: JobService,
        source: LibrarySource,
        objects: ObjectService,
        clock: Callable[[], datetime] = now,
        templates: Callable[[], Awaitable[list[dict[str, Any]]]] | None = None,
    ) -> None:
        self._store = store
        self._authorizer = authorizer
        self._jobs = jobs
        self._source = source
        self._objects = objects
        self._clock = clock
        self._templates = templates

    async def pin(self, principal: Principal) -> LibraryPin | None:
        require(self._authorizer, principal, Permission.LIBRARY_READ)
        return await self._store.library_pin()

    async def releases(self, principal: Principal) -> LibraryReleases:
        """Published versions, newest first, with the pinned one and newer ones marked."""
        require(self._authorizer, principal, Permission.LIBRARY_READ)
        try:
            found: list[LibraryRelease] = await self._source.releases()
        except ValueError as exc:
            raise Invalid(f"could not list library releases: {exc}", slug="fetch-failed") from exc
        pin = await self._store.library_pin()
        pinned = pin.version if pin else None
        floor = release_key(pinned)
        return LibraryReleases(
            pinned=pinned,
            data=[
                LibraryReleaseView(
                    version=r.version,
                    tag=r.tag,
                    commit=r.commit,
                    current=r.version == pinned,
                    newer=floor is None or (release_key(r.version) or ()) > floor,
                )
                for r in found
            ],
        )

    async def pull(self, principal: Principal, request: LibraryPullRequest) -> Job:
        require(self._authorizer, principal, Permission.LIBRARY_PULL)

        async def work(job: Job) -> JobOutcome:
            revision = await self._source.checkout(request.version, request.commit)
            try:
                manifest, objects = await asyncio.to_thread(bundles.read_directory, revision.root)
            except bundles.BundleError as exc:
                raise Invalid(str(exc)) from exc
            replacements = parse_replacements(manifest)
            await asyncio.to_thread(check_library, objects)
            at = utc(self._clock())
            before = await self._store.graph()
            after = with_library(before, objects)
            report = await asyncio.to_thread(compare, before, after, at)
            held = await self._store.library_pin()
            report["from_version"] = held.version if held else None
            change = projection_change(before, objects)
            report["changed"] = len(change["changed"])
            report["replacements"] = [
                r.model_dump(exclude_none=True) for r in references(before, replacements)
            ]
            templates = await self._templates() if self._templates else []
            report["integrations"] = template_impact(templates, before, after, replacements)
            if request.dry_run:
                report.update(
                    dry_run=True,
                    version=revision.version,
                    commit=revision.commit,
                    objects=len(objects),
                    added=len(change["added"]),
                    replaced=len(change["replaced"]),
                    revoked=change["revoked"],
                )
                return JobOutcome(report=report)
            pin = LibraryPin(
                version=revision.version, commit=revision.commit, replacements=replacements or None
            )
            change = await self._store.replace_projection(
                LIBRARY, objects, at, principal.actor_id, library_pin=pin
            )
            report.update(
                version=revision.version,
                commit=revision.commit,
                objects=len(objects),
                added=len(change.added),
                replaced=len(change.replaced),
                revoked=change.revoked,
            )
            return JobOutcome(report=report)

        return await self._jobs.submit(
            principal, "library_pull", request.model_dump(exclude_none=True), work
        )

    # --- renamed ids (RFC 0002 section 5) ---------------------------------------------------

    async def replacements(self, principal: Principal) -> LibraryReplacements:
        """Retired ids the pinned revision renamed that organization objects still reference."""
        require(self._authorizer, principal, Permission.LIBRARY_READ)
        pin = await self._store.library_pin()
        graph = await self._store.graph()
        return LibraryReplacements(data=references(graph, (pin and pin.replacements) or []))

    async def apply_replacements(
        self, principal: Principal, request: ReplacementApply
    ) -> ReplacementResult:
        """Re-point organization references to retired ids, one new revision per object.

        Each object goes through the ordinary update path, so the operator's write
        permission for its type, validation, and graph constraints all apply. An object
        that cannot be updated is skipped and reported; the rest are still written.
        """
        require(self._authorizer, principal, Permission.LIBRARY_PULL)
        pending = (await self.replacements(principal)).data
        if request.ids is not None:
            unknown = set(request.ids) - {r.id for r in pending}
            if unknown:
                raise Invalid(f"nothing references {', '.join(sorted(unknown))}")
            pending = [r for r in pending if r.id in request.ids]
        table = {r.id: r for r in pending}
        pin = await self._store.library_pin()
        every = {r.id: r for r in (pin and pin.replacements) or []}
        targets = sorted({ref.object_id for r in pending for ref in r.references})
        updated, skipped = [], []
        for object_id in targets:
            row = await self._store.get(object_id)
            if row is None:
                continue
            spec = SPECS.get(row.obj.type)
            try:
                if spec is None:
                    raise Invalid(f"{row.obj.type} objects are not edited here")
                if isinstance(row.obj, MappingReview):
                    updated.append(await self._carry_review(principal, row.obj, every))
                    continue
                body = rewrite(row.obj.body(), table)
                await self._objects.update(principal, spec, object_id, body, row.obj.modified)
                updated.append(object_id)
            except FathomError as exc:
                skipped.append(SkippedObject(object_id=object_id, detail=_problem(exc)))
        return ReplacementResult(updated=updated, skipped=skipped)

    async def _carry_review(
        self, principal: Principal, review: MappingReview, every: dict[str, Replacement]
    ) -> str:
        """Review the successor mapping the same way, then revoke `review`. Returns the new id.

        A review names one mapping revision for good (RFC 0002 section 6), so it moves only
        when the successor makes the same statement: the same relationship between the
        same endpoints once those are re-pointed too.
        """
        graph = await self._store.graph()
        successor_id = every[review.mapping_ref].replaced_by
        old, new = graph.get(review.mapping_ref), graph.get(successor_id)

        def statement(m) -> tuple:
            refs = rewrite(
                {"s": m.source_ref, "t": m.target_ref, "c": m.combined_with_refs}, every, False
            )
            return (refs["s"], refs["t"], sorted(refs["c"] or []), m.relationship)

        if not isinstance(old, Mapping) or not isinstance(new, Mapping):
            raise Invalid(f"{review.mapping_ref} or {successor_id} is not a mapping")
        if statement(old) != statement(new):
            raise Invalid(f"{successor_id} states something different; review it afresh")
        created = await self._objects.create(
            principal,
            SPECS["mapping_review"],
            {
                "mapping_ref": successor_id,
                "review_status": review.review_status,
                "summary": review.summary,
                "name": review.name,
            },
        )
        await self._objects.revoke(principal, SPECS["mapping_review"], review.id, review.modified)
        return created.id


def _problem(exc: FathomError) -> str:
    """One line for a refused write: its detail and any field errors."""
    fields = [f"{e.pointer}: {e.detail}" for e in getattr(exc, "errors", None) or []]
    return "; ".join([p for p in [exc.detail, *fields] if p]) or exc.slug
