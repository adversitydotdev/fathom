"""RFC 0001 section 8 status reason parity with ogrl-rs (shared fixture)."""

import json
from datetime import datetime
from pathlib import Path

from fathom.kernel import status
from fathom.kernel.graph import Graph
from fathom.kernel.models import parse
from tests.conftest import C1, C2, LIB_BASELINE, STAMP, library_objects

FIXTURE = Path(__file__).parent / "fixtures" / "status_reasons_expected.json"
STAMP_ENV = {"spec_version": "0.1.0", "created": STAMP, "modified": STAMP}
AT = datetime.fromisoformat(json.loads(FIXTURE.read_text())["evaluation"].replace("Z", "+00:00"))


def library_graph(*extra: dict) -> Graph:
    library = [parse(o) for o in library_objects()]
    objects = [parse(o) for o in extra]
    return Graph([*library, *objects], [o.id for o in library], [])


def base_org() -> list[dict]:
    return [
        {
            "type": "component",
            "id": "component--com.example.idp",
            **STAMP_ENV,
            "name": "IdP",
            "kind": "service",
        },
        {
            "type": "system",
            "id": "system--com.acme.prod",
            **STAMP_ENV,
            "name": "Prod",
            "component_refs": ["component--com.example.idp"],
        },
        {
            "type": "program",
            "id": "program--com.acme.p",
            **STAMP_ENV,
            "name": "P",
            "system_ref": "system--com.acme.prod",
            "baseline_ref": LIB_BASELINE,
        },
    ]


def _case_graph(name: str) -> Graph:
    extra = base_org()
    if name == "out_of_scope_reason_breakdown":
        extra.extend(
            [
                {
                    "type": "implementation",
                    "id": "implementation--com.acme.ac-01",
                    **STAMP_ENV,
                    "origin": "organization",
                    "component_ref": "component--com.example.idp",
                    "control_ref": C1,
                    "status": "implemented",
                    "responsibility": "customer",
                },
                {
                    "type": "implementation",
                    "id": "implementation--com.acme.ac-02",
                    **STAMP_ENV,
                    "origin": "organization",
                    "component_ref": "component--com.example.idp",
                    "control_ref": C2,
                    "status": "not-applicable",
                    "responsibility": "provider",
                },
            ]
        )
    elif name == "mixed_out_of_scope":
        extra.append(
            {
                "type": "component",
                "id": "component--com.acme.app",
                **STAMP_ENV,
                "name": "App",
                "kind": "software",
            }
        )
        for obj in extra:
            if obj.get("id") == "system--com.acme.prod":
                obj["component_refs"] = ["component--com.example.idp", "component--com.acme.app"]
        extra.extend(
            [
                {
                    "type": "implementation",
                    "id": "implementation--com.acme.idp-ac-01",
                    **STAMP_ENV,
                    "origin": "organization",
                    "component_ref": "component--com.example.idp",
                    "control_ref": C1,
                    "status": "implemented",
                    "responsibility": "customer",
                },
                {
                    "type": "implementation",
                    "id": "implementation--com.acme.app-ac-01",
                    **STAMP_ENV,
                    "origin": "organization",
                    "component_ref": "component--com.acme.app",
                    "control_ref": C1,
                    "status": "not-applicable",
                    "responsibility": "provider",
                },
            ]
        )
    elif name == "gap_no_implementation":
        pass
    elif name == "gap_planned":
        extra.append(
            {
                "type": "implementation",
                "id": "implementation--com.acme.ac-01",
                **STAMP_ENV,
                "system_ref": "system--com.acme.prod",
                "control_ref": C1,
                "status": "planned",
                "responsibility": "provider",
            }
        )
    else:
        raise AssertionError(f"unknown fixture case {name}")
    return library_graph(*extra)


def test_shared_status_reason_fixture():
    fixture = json.loads(FIXTURE.read_text())
    program_id = fixture["program_id"]
    for case in fixture["cases"]:
        graph = _case_graph(case["name"])
        program = graph.program(program_id)
        assert program is not None
        evaluated = status.evaluate(graph, program, AT)
        by_id = {c.control_id: c for c in evaluated.controls}
        for control_id, expect in case.get("expect_controls", {}).items():
            control = by_id[control_id]
            assert control.state == expect["state"], case["name"]
            if "out_of_scope_reason" in expect:
                assert control.out_of_scope_reason == expect["out_of_scope_reason"], case["name"]
            if "reason_codes" in expect:
                assert [r.code for r in control.reasons] == expect["reason_codes"], case["name"]
            if "reason_codes_include" in expect:
                codes = [r.code for r in control.reasons]
                for code in expect["reason_codes_include"]:
                    assert code in codes, case["name"]
        summary_expect = case.get("expect_summary")
        if summary_expect:
            summary = status.summarize(graph, program, AT)
            for key, value in summary_expect.get("out_of_scope_reasons", {}).items():
                assert summary.out_of_scope_reasons.get(key, 0) == value, case["name"]


def test_organization_subservice_is_out_of_scope_without_responsibility_gap():
    graph = library_graph(*base_org())
    party_id = "party--com.acme.msp"
    party_row = parse(
        {
            "type": "party",
            "id": party_id,
            **STAMP_ENV,
            "name": "Managed SecOps",
            "kind": "organization",
        }
    )
    impl = parse(
        {
            "type": "implementation",
            "id": "implementation--com.acme.sub-ac-01",
            **STAMP_ENV,
            "system_ref": "system--com.acme.prod",
            "control_ref": C1,
            "status": "implemented",
            "responsibility": "subservice",
            "subservice_ref": party_id,
        }
    )
    graph = Graph([*graph.objects.values(), party_row, impl], graph.library_ids, graph.provider_ids)
    program = graph.program("program--com.acme.p")
    assert program is not None
    control = next(c for c in status.evaluate(graph, program, AT).controls if c.control_id == C1)
    assert not any("not the organization's" in f for f in control.failed)
    assert control.out_of_scope_reason == status.OOS_ORG_SUBSERVICE


def test_gap_reasons_name_the_object_to_fix() -> None:
    reasons = status.gap_reasons_for_failures(
        [
            "test t-1: no methodology has been defined",
            "test t-2 has no result for impl-1",
            "evidence ev-1 cited by r-1 is expired, revoked, or incomplete",
            "provider's half half-1: evidence ev-2 has expired",
            "impl-1: status is planned",
        ]
    )
    assert [(r.test_id, r.evidence_id, r.implementation_id) for r in reasons] == [
        ("t-1", None, None),
        ("t-2", None, "impl-1"),
        (None, "ev-1", None),
        (None, "ev-2", "half-1"),
        (None, None, "impl-1"),
    ]
