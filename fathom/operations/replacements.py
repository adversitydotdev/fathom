"""Organization references to library ids the publisher renamed (RFC 0002 section 5).

A library manifest's `replacements` (RFC 0001 section 6.5) map retired ids to their
successors. A pull revokes the retired ids and reports which organization objects
still reference them; re-pointing those references is a separate operator action.
A reference is any string value equal to a retired id or starting with `{id}#`.
"""

from collections.abc import Iterable, Mapping
from typing import Any

from pydantic import BaseModel, ValidationError

from fathom.errors import Invalid
from fathom.kernel.graph import Graph
from fathom.operations.records import Replacement

# Envelope fields that never hold a reference to library content.
SKIPPED = frozenset({"id", "type", "spec_version", "created", "modified", "extensions"})


class Reference(BaseModel):
    object_id: str
    type: str
    pointers: list[str]


class ReplacementReferences(BaseModel):
    id: str
    replaced_by: str
    since: str | None = None
    references: list[Reference]


class LibraryReplacements(BaseModel):
    data: list[ReplacementReferences]


class ReplacementApply(BaseModel):
    """Which retired ids to re-point; every pending one when omitted."""

    ids: list[str] | None = None


class SkippedObject(BaseModel):
    object_id: str
    detail: str


class ReplacementResult(BaseModel):
    updated: list[str]
    skipped: list[SkippedObject]


def parse_replacements(manifest: Mapping[str, Any]) -> list[Replacement]:
    try:
        return [Replacement.model_validate(e) for e in manifest.get("replacements") or []]
    except ValidationError as exc:
        raise Invalid(f"bundle.yaml replacements: {exc}") from exc


def _retired(value: str, table: Mapping[str, Replacement]) -> Replacement | None:
    return table.get(value.split("#", 1)[0])


def _walk(value: Any, pointer: str, table: Mapping[str, Replacement], hits: list) -> None:
    if isinstance(value, str):
        found = _retired(value, table)
        if found is not None:
            hits.append((found.id, pointer))
    elif isinstance(value, dict):
        for key, item in value.items():
            if pointer or key not in SKIPPED:
                _walk(item, f"{pointer}/{_escape(key)}", table, hits)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _walk(item, f"{pointer}/{index}", table, hits)


def _escape(key: str) -> str:
    return key.replace("~", "~0").replace("/", "~1")


def references(graph: Graph, replacements: Iterable[Replacement]) -> list[ReplacementReferences]:
    """Every retired id that a current organization object still references."""
    table = {r.id: r for r in replacements}
    if not table:
        return []
    found: dict[str, dict[str, Reference]] = {}
    for obj in sorted(graph.objects.values(), key=lambda o: o.id):
        if not graph.is_organization(obj.id) or obj.is_revoked:
            continue
        hits: list[tuple[str, str]] = []
        _walk(obj.body(), "", table, hits)
        for retired, pointer in hits:
            refs = found.setdefault(retired, {})
            ref = refs.setdefault(obj.id, Reference(object_id=obj.id, type=obj.type, pointers=[]))
            ref.pointers.append(pointer)
    return [
        ReplacementReferences(
            id=r.id, replaced_by=r.replaced_by, since=r.since, references=list(found[r.id].values())
        )
        for r in table.values()
        if r.id in found
    ]


def rewrite(value: Any, table: Mapping[str, Replacement], top: bool = True) -> Any:
    """`value` with each reference to a retired id pointed at its successor."""
    if isinstance(value, str):
        found = _retired(value, table)
        return found.replaced_by + value[len(found.id) :] if found else value
    if isinstance(value, dict):
        return {
            k: (v if top and k in SKIPPED else rewrite(v, table, False)) for k, v in value.items()
        }
    if isinstance(value, list):
        return [rewrite(v, table, False) for v in value]
    return value
