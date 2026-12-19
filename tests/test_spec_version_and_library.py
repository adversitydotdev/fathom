"""Spec 0.2.x readability and ogrl-library HEAD with RFC 0001 §6.3 mapping IDs."""

import asyncio

from fathom.adapters.library import GitLibrary
from fathom.kernel import bundles
from fathom.kernel.ids import is_reserved, split
from fathom.kernel.models import Requirement, parse, readable_spec_version
from fathom.operations.library import check_library
from tests.conftest import STAMP

FATHOM_LIBRARY = "https://github.com/adversitydotdev/ogrl-library"


def test_readable_spec_version_accepts_0_1_0_2_and_0_3_patches():
    assert readable_spec_version("0.1.0")
    assert readable_spec_version("0.1.9")
    assert readable_spec_version("0.2.0")
    assert readable_spec_version("0.2.3")
    assert readable_spec_version("0.3.0")
    assert readable_spec_version("0.3.2")
    assert not readable_spec_version("1.0.0")


def test_parse_spec_0_2_objects_with_section_6_3_ids():
    req = Requirement.model_validate(
        {
            "type": "requirement",
            "id": "requirement--soc2-tsc-2017-cc6.1",
            "spec_version": "0.2.0",
            "created": STAMP,
            "modified": STAMP,
            "name": "Logical access",
            "framework_ref": "framework--soc2-tsc-2017",
            "class": "criterion",
        }
    )
    assert req.spec_version == "0.2.0"
    mapping = parse(
        {
            "type": "mapping",
            "id": "mapping--ogrl-ac-01_to_soc2-tsc-2017-cc6.1",
            "spec_version": "0.2.1",
            "created": STAMP,
            "modified": STAMP,
            "source_ref": "control--ogrl-ac-01",
            "target_ref": "requirement--soc2-tsc-2017-cc6.1",
            "relationship": "equal-to",
        }
    )
    assert mapping.spec_version == "0.2.1"
    _, remainder = split(mapping.id)
    assert "_to_" in remainder
    assert is_reserved(mapping.id)


def test_fathom_library_main_passes_kernel_and_fathom_rs_checks():
    """ogrl-library main after the §6.3 ID rename (spec 0.2.0); needs network."""

    async def pull() -> list:
        lib = GitLibrary(FATHOM_LIBRARY)
        revision = await lib.checkout(None, "HEAD")
        _, objects = bundles.read_directory(revision.root)
        check_library(objects)
        return objects

    objects = asyncio.run(pull())
    assert any(o.spec_version.startswith("0.2.") for o in objects)
    ids = {o.id for o in objects if o.type == "mapping"}
    assert any("_to_" in oid for oid in ids)
    assert not any("-to-" in oid for oid in ids)


def test_git_library_resolves_bare_version_tag(tmp_path):
    """release-please tags ogrl-library releases as bare `{version}` (e.g. `0.5.0`)."""
    import subprocess

    repo = tmp_path / "lib"
    (repo / "library").mkdir(parents=True)
    (repo / "library" / "bundle.yaml").write_text(
        'type: bundle\nid: bundle--ogrl-library\nspec_version: "0.2.0"\n'
        f'created: "{STAMP}"\nmodified: "{STAMP}"\nname: Test\nversion: "0.5.0"\n'
    )

    def git(*args: str) -> None:
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=repo,
            check=True,
            capture_output=True,
        )

    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "init")
    git("tag", "0.5.0")

    lib = GitLibrary(str(repo))
    try:
        revision = asyncio.run(lib.checkout("0.5.0", None))
        assert revision.version == "0.5.0"
    finally:
        lib.cleanup()


def test_releases_from_tags_prefer_library_v_and_sort_newest_first():
    from fathom.adapters.library import releases_from_tags

    refs = {
        "library-v0.4.1": "a",
        "v0.4.1": "b",
        "0.5.0": "c",
        "library-v0.10.0": "d",
        "v1.0.0-rc1": "e",
        "release-notes": "f",
    }
    assert [(r.version, r.tag, r.commit) for r in releases_from_tags(refs)] == [
        ("0.10.0", "library-v0.10.0", "d"),
        ("0.5.0", "0.5.0", "c"),
        ("0.4.1", "library-v0.4.1", "a"),
    ]
