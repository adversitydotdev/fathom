"""Installing integration archives, upgrades, rollbacks, and template updates (RFC 0005 s4, s8)."""

import asyncio
import gzip
import hashlib
import io
import json
import shutil
import tarfile
from pathlib import Path

import pytest
import yaml

from fathom import container
from fathom.integrations.archive import read_archive
from fathom.integrations.host import SubprocessHost
from fathom.integrations.manifest import PackageError
from tests.conftest import C1, LIB_TEST, PRINCIPALS, Api

FAKE = Path(__file__).parent / "integrations" / "fake"
SDK_ARCHIVE = Path(__file__).parent / "integrations" / "archives" / "dev.ogrl.sdkdemo-0.1.0.tar.gz"
ID = "dev.ogrl.fake2"
ADMIN = PRINCIPALS["administrator"]


def build(tmp: Path, version: str, edit=None) -> bytes:
    """The fake package as `dev.ogrl.fake2` at `version`, as a .tar.gz."""
    root = tmp / f"pkg-{version}-{len(list(tmp.iterdir()))}"
    shutil.copytree(FAKE, root)
    manifest = yaml.safe_load((root / "manifest.yaml").read_text())
    manifest["id"], manifest["version"] = ID, version
    for template in manifest["templates"]:
        template["test"]["run"]["source"] = f"{ID}/users@1"
    if edit:
        edit(manifest)
    (root / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    code = (root / "fake_integration.py").read_text()
    code = code.replace('"dev.ogrl.fake", "0.1.0"', f'"{ID}", "{version}"')
    (root / "fake_integration.py").write_text(code)
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        for path in sorted(root.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                tar.add(path, arcname=path.relative_to(root).as_posix())
    return gzip.compress(raw.getvalue(), mtime=0)


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def app(make_app, tmp_path):
    return make_app(allow_local_integrations=True)


@pytest.fixture
def api(app, pulled) -> Api:
    return pulled


def install(api: Api, tmp_path: Path, content: bytes, **body) -> dict:
    path = tmp_path / f"archive-{hashlib.sha256(content).hexdigest()[:8]}.tar.gz"
    path.write_bytes(content)
    return api.post("/integrations", {"url": str(path), **body}, expect=202)


def test_template_rule_with_split_is_refused_at_load(api, tmp_path):
    def bad_assert(manifest):
        manifest["templates"][0]["test"]["run"]["assert"] = 'split(item.status, "")'

    job = install(api, tmp_path, build(tmp_path, "0.1.1", bad_assert))
    assert job["error"]["type"] == "urn:fathom:problem:bad-package"
    detail = job["error"]["detail"]
    assert ID in detail
    assert "mfa-enforcement" in detail
    assert "unsupported function split" in detail


def test_template_rule_valid_expressions_load(api, tmp_path):
    job = install(api, tmp_path, build(tmp_path, "0.1.2"))
    assert job["status"] == "succeeded", job


def test_install_from_a_url_and_list_versions(api, tmp_path):
    content = build(tmp_path, "0.1.0")
    job = install(api, tmp_path, content, digest=hashlib.sha256(content).hexdigest())
    assert job["status"] == "succeeded", job
    assert job["report"] == {
        "id": ID,
        "version": "0.1.0",
        "digest": hashlib.sha256(content).hexdigest(),
        "enabled": True,
    }
    view = api.get(f"/integrations/{ID}")
    assert (view["version"], view["tier"]) == ("0.1.0", "local")
    (version,) = api.get(f"/integrations/{ID}/versions")["data"]
    assert (version["enabled"], version["installed_by"]) == (True, ADMIN.actor_id)

    # Reinstalling the same bytes is a no-op; other bytes under the same version are refused.
    assert install(api, tmp_path, content)["status"] == "succeeded"
    other = install(api, tmp_path, build(tmp_path, "0.1.0", lambda m: m.update(name="Other")))
    assert other["error"]["type"] == "urn:fathom:problem:version-immutable"


def test_install_refusals(make_app, api, tmp_path):
    content = build(tmp_path, "0.1.0")
    wrong = install(api, tmp_path, content, digest="0" * 64)
    assert wrong["error"]["type"] == "urn:fathom:problem:digest-mismatch"

    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        info = tarfile.TarInfo("../escape.py")
        info.size = 1
        tar.addfile(info, io.BytesIO(b"x"))
    bad = install(api, tmp_path, gzip.compress(raw.getvalue()))
    assert bad["error"]["type"] == "urn:fathom:problem:bad-package"

    def as_directory_package(manifest):
        manifest["id"] = "dev.ogrl.fake"
        manifest["templates"][0]["test"]["run"]["source"] = "dev.ogrl.fake/users@1"

    clash = install(api, tmp_path, build(tmp_path, "0.1.0", as_directory_package))
    assert clash["error"]["type"] == "urn:fathom:problem:static-integration"

    strict, _ = make_app(allow_local_integrations=False)
    job = install(Api(strict, "administrator"), tmp_path, content)
    assert job["error"]["type"] == "urn:fathom:problem:untrusted-integration"

    Api(api.client, "contributor").post("/integrations", {"url": "x"}, expect=403)


def test_upgrade_with_template_update_breaking_refusal_and_rollback(api, tmp_path):
    assert install(api, tmp_path, build(tmp_path, "0.1.0"))["status"] == "succeeded"
    test = api.post(f"/integrations/{ID}/templates/mfa-enforcement/enable", expect=201)
    assert test["run"]["assert"] == "item.mfa"
    assert api.get(f"/integrations/{ID}/template-updates")["data"] == []

    def stricter(manifest):
        manifest["templates"][0]["test"]["run"]["assert"] = "item.mfa && item.admin != null"

    assert install(api, tmp_path, build(tmp_path, "0.2.0", stricter))["status"] == "succeeded"
    (update,) = api.get(f"/integrations/{ID}/template-updates")["data"]
    assert (update["test_id"], update["from_version"], update["to_version"]) == (
        test["id"],
        "0.1.0",
        "0.2.0",
    )
    assert update["changes"] == ["run"]
    applied = api.post(
        f"/integrations/{ID}/template-updates/{test['id']}/apply",
        if_match=update["modified"],
        expect=200,
    )
    assert applied["run"]["assert"] == "item.mfa && item.admin != null"
    assert applied["extensions"]["dev.ogrl.integration"]["version"] == "0.2.0"
    assert api.get(f"/integrations/{ID}/template-updates")["data"] == []

    def renamed(manifest):
        manifest["resources"][0]["version"] = 2
        manifest["templates"][0]["test"]["run"]["source"] = f"{ID}/users@2"

    breaking = install(api, tmp_path, build(tmp_path, "0.3.0", renamed))
    assert breaking["error"]["type"] == "urn:fathom:problem:upgrade-breaks-tests"
    assert test["id"] in breaking["error"]["detail"]
    versions = {v["version"]: v["enabled"] for v in api.get(f"/integrations/{ID}/versions")["data"]}
    assert versions == {"0.1.0": False, "0.2.0": True, "0.3.0": False}
    api.post(f"/integrations/{ID}/versions/0.3.0/enable", expect=409)

    assert api.post(f"/integrations/{ID}/versions/0.1.0/enable", expect=200)["version"] == "0.1.0"
    api.post(f"/integrations/{ID}/versions/9.9.9/enable", expect=404)


def test_another_process_loads_what_this_one_enabled(app, api, tmp_path, make_app):
    _, c = app
    assert install(api, tmp_path, build(tmp_path, "0.1.0"))["status"] == "succeeded"
    other = container.build(
        authenticator=c.authenticator,
        store=c.store,
        blobs=c.blobs,
        connections=c.integrations._store,
        allow_local_integrations=True,
    )
    assert [v.id for v in run(other.integrations.list_integrations(ADMIN))] == [ID]
    assert other.integrations.package(ID).root is None  # loaded from memory, never unpacked


def test_an_sdk_built_archive_runs_from_its_bundled_wheel(api, tmp_path, app):
    _, c = app
    content = SDK_ARCHIVE.read_bytes()
    job = api._call(
        "POST",
        "/integrations/archives",
        202,
        files={"file": ("sdkdemo.tar.gz", content, "application/gzip")},
        data={"digest": hashlib.sha256(content).hexdigest()},
    )
    assert job["status"] == "succeeded", job
    package = c.integrations.package("dev.ogrl.sdkdemo")
    assert package.root is None
    assert any(name.endswith(".whl") for name in package.files)
    snapshot = {"items": [{"id": "1", "name": "alpha", "enabled": False}]}
    out = run(
        SubprocessHost().check(
            package,
            "all-enabled",
            1,
            {},
            {},
            {"dev.ogrl.sdkdemo/items@1": json.dumps(snapshot).encode()},
            30,
        )
    )
    assert (out.outcome, out.summary) == ("fail", "1 of 1 items are disabled")


def test_template_tests_still_run_after_install(api, tmp_path, app, program):
    """An installed package drives a rule run end to end, like a directory one."""
    _, c = app
    assert install(api, tmp_path, build(tmp_path, "0.1.0"))["status"] == "succeeded"
    component = api.post("/components", {"name": "IdP", "kind": "software"})
    impl = api.post(
        "/implementations",
        {
            "component_ref": component["id"],
            "control_ref": C1,
            "status": "implemented",
            "responsibility": "customer",
        },
    )
    connection = api.post(
        "/connections",
        {
            "integration_id": ID,
            "name": "fake2",
            "config": {"dataset": "acme"},
            "auth_kind": "fields",
            "bindings": [component["id"]],
        },
    )
    api._call(
        "PUT", f"/connections/{connection['id']}/secrets/FAKE_TOKEN", 200, json={"value": "s3cret"}
    )
    test = api.post(f"/integrations/{ID}/templates/mfa-enforcement/enable", expect=201)
    assert test["fulfills_ref"] == LIB_TEST
    job = api.post(f"/tests/{test['id']}/runs", {"implementation_id": impl["id"]}, expect=202)
    result = api.get(f"/results/{job['result_id']}")
    assert (result["outcome"], result["summary"]) == ("fail", "1 of 2 selected items pass")


@pytest.mark.parametrize(
    ("name", "kind"),
    [("/abs.py", tarfile.REGTYPE), ("a/../../b.py", tarfile.REGTYPE), ("link", tarfile.SYMTYPE)],
)
def test_reading_an_archive_refuses_unsafe_entries(name, kind):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        info = tarfile.TarInfo(name)
        info.type = kind
        info.linkname = "/etc/passwd" if kind == tarfile.SYMTYPE else ""
        tar.addfile(info, io.BytesIO(b"") if kind == tarfile.REGTYPE else None)
    with pytest.raises(PackageError):
        read_archive(gzip.compress(raw.getvalue()))


def test_integrations_need_no_writable_filesystem(api, tmp_path, app, program, monkeypatch):
    """RFC 0005 section 7: install, collect, a rule run, and a code check, with every way
    the server could write a temporary file turned off."""
    archive = tmp_path / "fake2.tar.gz"
    archive.write_bytes(build(tmp_path, "0.1.0"))  # before the filesystem goes read-only

    def refuse(*args, **kwargs):
        raise OSError(30, "Read-only file system")

    import tempfile

    for name in ("mkdtemp", "mkstemp", "TemporaryDirectory", "NamedTemporaryFile"):
        monkeypatch.setattr(tempfile, name, refuse)
    monkeypatch.setattr(Path, "write_bytes", refuse)
    monkeypatch.setattr(Path, "write_text", refuse)
    monkeypatch.setattr(Path, "mkdir", refuse)

    assert api.post("/integrations", {"url": str(archive)}, expect=202)["status"] == "succeeded"
    component = api.post("/components", {"name": "IdP", "kind": "software"})
    impl = api.post(
        "/implementations",
        {
            "component_ref": component["id"],
            "control_ref": C1,
            "status": "implemented",
            "responsibility": "customer",
        },
    )
    connection = api.post(
        "/connections",
        {
            "integration_id": ID,
            "name": "fake2",
            "config": {"dataset": "acme"},
            "auth_kind": "fields",
            "bindings": [component["id"]],
        },
    )
    api._call(
        "PUT", f"/connections/{connection['id']}/secrets/FAKE_TOKEN", 200, json={"value": "s3cret"}
    )
    assert (
        api.post(f"/connections/{connection['id']}/validate", expect=202)["status"] == "succeeded"
    )

    rule = api.post(f"/integrations/{ID}/templates/mfa-enforcement/enable", expect=201)
    job = api.post(f"/tests/{rule['id']}/runs", {"implementation_id": impl["id"]}, expect=202)
    assert api.get(f"/results/{job['result_id']}")["summary"] == "1 of 2 selected items pass"

    check = api.post(
        "/tests",
        {
            "name": "admins",
            "control_ref": C1,
            "method": "automated",
            "interval": "daily",
            "run": {
                "runner": "integration",
                "check": f"{ID}/admins-have-mfa@1",
                "sources": [f"{ID}/users@1"],
            },
        },
    )
    job = api.post(f"/tests/{check['id']}/runs", {"implementation_id": impl["id"]}, expect=202)
    result = api.get(f"/results/{job['result_id']}")
    assert (result["outcome"], result["summary"]) == ("fail", "1 admins without MFA")

    shell = api.post(
        "/tests",
        {
            "name": "shell",
            "control_ref": C1,
            "method": "automated",
            "interval": "daily",
            "run": {"runner": "shell", "command": "true"},
        },
    )
    job = api.post(f"/tests/{shell['id']}/runs", {"implementation_id": impl["id"]}, expect=202)
    result = api.get(f"/results/{job['result_id']}")
    assert result["outcome"] == "error"
    assert "needs a writable temporary directory" in result["summary"]


def test_a_pull_preview_names_templates_it_breaks(make_app, tmp_path):
    """RFC 0005 section 8: the impact report lists templates whose refs stop resolving."""
    from fathom.adapters.library import DirectoryLibrary
    from tests.conftest import library_objects, write_library

    v1 = write_library(tmp_path / "v1", library_objects(), "0.1.0")
    renamed = json.loads(json.dumps(library_objects()).replace("ogrl-ac-01", "ogrl-ac-07"))
    v2 = write_library(
        tmp_path / "v2",
        renamed,
        "0.2.0",
        [{"id": C1, "replaced_by": "control--ogrl-ac-07", "since": "0.2.0"}],
    )
    client, c = make_app(allow_local_integrations=True, library_source=DirectoryLibrary(v1, "one"))
    api = Api(client, "administrator")
    api.post("/library/pull", {"version": "0.1.0"}, expect=202)
    assert install(api, tmp_path, build(tmp_path, "0.1.0"))["status"] == "succeeded"
    object.__setattr__(c.library, "_source", DirectoryLibrary(v2, "two"))

    report = api.post("/library/pull", {"version": "0.2.0", "dry_run": True}, expect=202)["report"]
    [impact] = [i for i in report["integrations"] if i["integration"] == ID]
    assert impact["integration"] == ID and impact["template"] == "mfa-enforcement"
    assert (impact["before"], impact["after"]) == (True, False)
    assert {"field": "control_ref", "id": C1, "replaced_by": "control--ogrl-ac-07"} in impact[
        "unresolved"
    ]


def write_registry(root: Path, versions: list[dict]) -> Path:
    (root / "index").mkdir(parents=True, exist_ok=True)
    (root / "index" / f"{ID}.yaml").write_text(
        yaml.safe_dump(
            {"id": ID, "name": "Fake 2", "publisher": "ogrl.dev", "versions": versions},
            sort_keys=False,
        )
    )
    return root


def test_registry_offers_the_newest_version_the_pinned_library_admits(make_app, tmp_path):
    from fathom.adapters.registry import DirectoryRegistry

    def v(version, library):
        url = f"https://example.test/{ID}-{version}.tar.gz"
        return {"version": version, "url": url, "digest": "0" * 64, "library": library}

    registry = DirectoryRegistry(
        write_registry(tmp_path / "registry", [v("0.3.0", ">=9.0.0"), v("0.2.0", ">=0.1.0")]), "abc"
    )
    client, _ = make_app(allow_local_integrations=True, integration_registry=registry)
    api = Api(client, "administrator")
    api.post("/library/pull", {"version": "0.1.0"}, expect=202)
    before = api.get("/integrations/registry")
    [entry] = before["data"]
    assert (before["commit"], before["library"]) == ("abc", "0.1.0")
    assert entry["offered"]["version"] == "0.2.0" and entry["newest"] == "0.3.0"
    assert "installed" not in entry and entry["update"] is False

    assert install(api, tmp_path, build(tmp_path, "0.1.0"))["status"] == "succeeded"
    [entry] = api.get("/integrations/registry")["data"]
    assert (entry["installed"], entry["update"]) == ("0.1.0", True)


def test_no_registry_is_a_clear_error(make_app):
    client, _ = make_app()
    problem = Api(client, "administrator").get("/integrations/registry", expect=400)
    assert problem["type"] == "urn:fathom:problem:no-registry"


def test_templates_report_refs_the_pinned_library_renamed(make_app, tmp_path):
    from fathom.adapters.library import DirectoryLibrary
    from tests.conftest import library_objects, write_library

    renamed = json.loads(json.dumps(library_objects()).replace("ogrl-ac-01", "ogrl-ac-07"))
    v2 = write_library(
        tmp_path / "v2", renamed, "0.2.0", [{"id": C1, "replaced_by": "control--ogrl-ac-07"}]
    )
    client, c = make_app(allow_local_integrations=True)
    api = Api(client, "administrator")
    api.post("/library/pull", {"version": "0.1.0"}, expect=202)
    assert install(api, tmp_path, build(tmp_path, "0.1.0"))["status"] == "succeeded"
    assert api.get(f"/integrations/{ID}")["templates"][0]["unresolved"] == []

    object.__setattr__(c.library, "_source", DirectoryLibrary(v2, "two"))
    api.post("/library/pull", {"version": "0.2.0"}, expect=202)
    unresolved = api.get(f"/integrations/{ID}")["templates"][0]["unresolved"]
    assert {"field": "control_ref", "id": C1, "replaced_by": "control--ogrl-ac-07"} in unresolved
