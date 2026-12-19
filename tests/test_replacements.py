"""Finding and rewriting references to renamed library ids (RFC 0002 section 5)."""

from fathom.operations.records import Replacement
from fathom.operations.replacements import parse_replacements, rewrite

TABLE = {"control--old": Replacement(id="control--old", replaced_by="control--new")}


def test_rewrite_handles_fragments_lists_and_nesting():
    body = {
        "id": "implementation--x",
        "control_ref": "control--old",
        "parameter_values": {"note": "control--old#window"},
        "objective_refs": ["control--old#obj.a", "control--older", "control--other"],
        "extensions": {"tool": "control--old"},
    }
    assert rewrite(body, TABLE) == {
        "id": "implementation--x",
        "control_ref": "control--new",
        "parameter_values": {"note": "control--new#window"},
        "objective_refs": ["control--new#obj.a", "control--older", "control--other"],
        "extensions": {"tool": "control--old"},  # envelope fields are left alone
    }


def test_parse_replacements_reads_the_manifest():
    manifest = {
        "replacements": [{"id": "control--old", "replaced_by": "control--new", "since": "0.3.0"}]
    }
    assert parse_replacements(manifest) == [
        Replacement(id="control--old", replaced_by="control--new", since="0.3.0")
    ]
    assert parse_replacements({}) == []
