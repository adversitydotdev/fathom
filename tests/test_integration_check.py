"""`python -m fathom.integrations.check`: install an archive and enable its templates in memory."""

import asyncio

from fathom.integrations.check import check, main
from fathom.kernel.models import parse
from tests.conftest import library_objects
from tests.test_integration_installs import build

LIBRARY = [parse(o) for o in library_objects()]


def test_a_conforming_archive_passes(tmp_path):
    assert asyncio.run(check(build(tmp_path, "0.1.0"), LIBRARY)) == []


def test_a_manifest_fathom_refuses_fails_at_install(tmp_path):
    def slash_name(manifest):
        manifest["resources"][0]["name"] = "config/users"

    [failure] = asyncio.run(check(build(tmp_path, "0.1.0", slash_name), LIBRARY))
    assert failure.startswith("install: ")
    assert "resource names match [a-z0-9-]+" in failure


def test_template_refs_that_do_not_resolve_fail(tmp_path):
    def renamed_control(manifest):
        manifest["templates"][0]["test"]["control_ref"] = "control--ogrl-ia-01"

    [failure] = asyncio.run(check(build(tmp_path, "0.1.0", renamed_control), LIBRARY))
    assert "template mfa-enforcement" in failure
    assert "/control_ref: control--ogrl-ia-01 does not resolve" in failure


def test_a_template_without_control_ref_fails(tmp_path):
    def no_control(manifest):
        del manifest["templates"][0]["test"]["control_ref"]

    [failure] = asyncio.run(check(build(tmp_path, "0.1.0", no_control), LIBRARY))
    assert "/control_ref" in failure


def test_cli_exit_code(tmp_path, capsys):
    good = tmp_path / "good.tar.gz"
    good.write_bytes(build(tmp_path, "0.1.0"))
    # No --library: the fake template's refs cannot resolve, so the CLI reports and exits 1.
    assert main([str(good)]) == 1
    assert "does not resolve" in capsys.readouterr().err
