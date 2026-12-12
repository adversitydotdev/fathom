"""RFC 0001 0.3.0 authorization alerts (parity with ogrl-rs shared fixture)."""

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from fathom.kernel import constraints, status
from fathom.kernel.graph import Graph
from fathom.kernel.models import Authorization, System, parse, readable_spec_version
from tests.conftest import STAMP

FIXTURE = Path(__file__).parent / "fixtures" / "authorization_alerts_expected.json"
CTRL = "control--ogrl-ac-01"
LIB_BASELINE = "baseline--ogrl-test-auth"


def test_shared_authorization_alert_fixture():
    fixture = json.loads(FIXTURE.read_text())
    eval_date = date.fromisoformat(fixture["evaluation_date"])
    horizon = eval_date + timedelta(days=fixture["horizon_days"])
    for case in fixture["cases"]:
        auth = Authorization.model_validate(case["authorization"])
        assert status.authorization_alert(auth, horizon) == case["expect_alert"], case["name"]


def test_accepts_spec_0_3_0_authorization_without_expires():
    assert readable_spec_version("0.3.0")
    system = System.model_validate(
        {
            "type": "system",
            "id": "system--com.acme.prod",
            "spec_version": "0.3.0",
            "created": STAMP,
            "modified": STAMP,
            "name": "Prod",
            "parties": [
                {
                    "party_ref": "party--com.example.saas",
                    "role": "subservice",
                    "authorization": {
                        "identifier": "FR-1234567890",
                        "authorized": "2025-06-01",
                        "review_by": "2026-06-01",
                    },
                }
            ],
        }
    )
    assert system.spec_version == "0.3.0"
    graph = Graph(
        [
            parse(
                {
                    "type": "party",
                    "id": "party--com.example.saas",
                    "spec_version": "0.3.0",
                    "created": STAMP,
                    "modified": STAMP,
                    "name": "SaaS",
                    "kind": "organization",
                }
            ),
            system,
        ],
        [],
        [],
    )
    assert constraints.check(system, graph, "organization") == []


def _minimal_program_graph(system_parties: list) -> Graph:
    library = [
        {
            "type": "control",
            "id": CTRL,
            "spec_version": "0.1.0",
            "created": STAMP,
            "modified": STAMP,
            "display_id": "OGRL-AC-01",
            "name": "Unique identities",
            "origin": "standard",
            "statement": "Assign unique identities.",
            "objective": "One owner per account.",
        },
        {
            "type": "baseline",
            "id": LIB_BASELINE,
            "spec_version": "0.1.0",
            "created": STAMP,
            "modified": STAMP,
            "name": "Test",
            "control_refs": [CTRL],
        },
    ]
    lib_ids = [o["id"] for o in library]
    org = [
        {
            "type": "component",
            "id": "component--com.example.idp",
            "spec_version": "0.1.0",
            "created": STAMP,
            "modified": STAMP,
            "name": "IdP",
            "kind": "service",
        },
        {
            "type": "system",
            "id": "system--com.acme.prod",
            "spec_version": "0.3.0",
            "created": STAMP,
            "modified": STAMP,
            "name": "Prod",
            "component_refs": ["component--com.example.idp"],
            "parties": system_parties,
        },
        {
            "type": "program",
            "id": "program--com.acme.p",
            "spec_version": "0.1.0",
            "created": STAMP,
            "modified": STAMP,
            "name": "P",
            "system_ref": "system--com.acme.prod",
            "baseline_ref": LIB_BASELINE,
        },
        {
            "type": "implementation",
            "id": "implementation--com.example.idp-ac-01",
            "spec_version": "0.1.0",
            "created": STAMP,
            "modified": STAMP,
            "origin": "provider",
            "component_ref": "component--com.example.idp",
            "control_ref": CTRL,
            "status": "implemented",
            "responsibility": "provider",
        },
        {
            "type": "evidence",
            "id": "evidence--com.example.soc2",
            "spec_version": "0.1.0",
            "created": STAMP,
            "modified": STAMP,
            "name": "SOC 2",
            "method": "attestation",
            "implementation_ref": "implementation--com.example.idp-ac-01",
            "valid_until": "2027-06-01",
            "resource": {
                "uri": "https://example.com/soc2.pdf",
                "digest": {"algorithm": "sha-256", "value": "00"},
            },
        },
    ]
    objects = [parse(o) for o in library + org]
    return Graph(objects, lib_ids, [])


def test_past_expires_alerts_without_changing_control_status():
    parties = [
        {
            "party_ref": "party--com.example.saas",
            "role": "subservice",
            "authorization": {
                "identifier": "FR-past",
                "authorized": "2024-01-01",
                "expires": "2026-01-01",
            },
        }
    ]
    graph = _minimal_program_graph(parties)
    at = datetime(2026, 11, 9, tzinfo=UTC)
    program = graph.program("program--com.acme.p")
    assert program is not None
    summary = status.summarize(graph, program, at)
    assert summary.authorization_alerts == 1
    evaluated = status.evaluate(graph, program, at, None)
    control = next(c for c in evaluated.controls if c.control_id == CTRL)
    assert control.state == "met"


def test_overdue_exception_counts_in_expiring_exceptions():
    graph = _minimal_program_graph([])
    impl_id = "implementation--com.example.idp-ac-01"
    exception = parse(
        {
            "type": "exception",
            "id": "exception--com.example.waiver",
            "spec_version": "0.1.0",
            "created": STAMP,
            "modified": STAMP,
            "implementation_ref": impl_id,
            "justification": "Cutover",
            "expires": "2026-01-01",
            "approver_ref": "party--com.acme.admin",
        }
    )
    graph = Graph([*graph.objects.values(), exception], graph.library_ids, graph.provider_ids)
    at = datetime(2026, 11, 9, tzinfo=UTC)
    program = graph.program("program--com.acme.p")
    assert program is not None
    summary = status.summarize(graph, program, at)
    assert summary.expiring_exceptions >= 1
