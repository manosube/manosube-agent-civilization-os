"""Issue #128 stage 2a: re-verifying a Runtime-resolved grounding, on fictional parties and keys.

Nothing handed over is believed: the Human signature on the natural path declaration, the exact
generations of both deployment declarations, the envelopes' outcomes and sources, the content
fingerprints (recomputed from the observed fields), the record bindings and both parties'
signatures are recomputed, then the stage-1 predicate runs at the execution envelope's own
``observed_at``.  The heaviest counterexample of the structural review comes first: a launch record
from the right deployment, consistent in body, run id, time and fingerprint, put there by hand --
it carries no launcher signature, so it never shows the natural path."""

from __future__ import annotations

import copy
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
import pytest

from manosube_agent_civilization.evidence import natural_path as NP


def _key(seed: int) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(bytes([seed]) * 32)


def _public(priv: Ed25519PrivateKey, key_id: str) -> dict[str, Any]:
    raw = priv.public_key().public_bytes(encoding=Encoding.Raw, format=PublicFormat.Raw)
    return {"algorithm": "ed25519", "key_id": key_id, "public_key": raw.hex()}


HUMAN, LAUNCHER, RUNNER, STRANGER = _key(1), _key(2), _key(3), _key(4)
HUMAN_KEY = _public(HUMAN, "KEY-HUMAN-EXAMPLE")
LAUNCH_DEP = "RUNTIME-DEPLOYMENT-DECLARATION-" + "A" * 64
RUN_DEP = "RUNTIME-DEPLOYMENT-DECLARATION-" + "B" * 64


def _sign(priv: Ed25519PrivateKey, key_id: str, payload: bytes) -> dict[str, Any]:
    return {"algorithm": "ed25519", "key_id": key_id, "value": priv.sign(payload).hex()}


def _npd(**over: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "schema_version": "0.1",
        "project_id": "PROJECT-EXAMPLE",
        "project_binding_ref": {"kind": "project_binding", "id": "BINDING-EXAMPLE"},
        "runtime_id": "runtime:example-nightly",
        "launcher": {
            "deployment_declaration": {
                "id": LAUNCH_DEP,
                "semantic_fingerprint": "sha256:" + "a" * 64,
                "generation": 0,
            },
            "signing_key": _public(LAUNCHER, "KEY-LAUNCHER-EXAMPLE"),
        },
        "runner": {
            "deployment_declaration": {
                "id": RUN_DEP,
                "semantic_fingerprint": "sha256:" + "b" * 64,
                "generation": 2,
            },
            "signing_key": _public(RUNNER, "KEY-RUNNER-EXAMPLE"),
        },
        "launch_path_ids": ["launch:example-nightly-timer"],
        "key_custody": {
            "launcher": "held only by the scheduler service; no interactive login can reach it",
            "runner": "held only by the runner service",
            "signs_only_registered_launches": True,
        },
        "freshness": {"max_run_age_seconds": 36 * 3600, "max_fetch_age_seconds": 2 * 3600},
        "human_authority_ref": {"kind": "human_authority", "id": "AUTH-EXAMPLE"},
        "status": "ACTIVE",
        "declared_at": "2027-01-01T00:00:00Z",
        "valid_from": "2027-01-01T00:00:00Z",
        "valid_until": "2027-12-31T23:59:59Z",
        "generation": 0,
        "predecessor_ref": None,
    }
    d.update(over)
    payload = NP.natural_path_declaration_signing_payload(d)
    import hashlib

    d["natural_path_declaration_id"] = (
        "NATURAL-PATH-DECLARATION-" + hashlib.sha256(payload).hexdigest().upper()
    )
    d["natural_path_declaration_semantic_fingerprint"] = (
        "sha256:" + hashlib.sha256(payload).hexdigest()
    )
    d["signature"] = _sign(HUMAN, "KEY-HUMAN-EXAMPLE", payload)
    return d


def _dep(dep_id: str, fp: str, gen: int) -> dict[str, Any]:
    return {
        "runtime_deployment_declaration_id": dep_id,
        "runtime_deployment_declaration_semantic_fingerprint": fp,
        "generation": gen,
    }


def _envelope(
    kind: str,
    npd: dict[str, Any],
    body: dict[str, Any],
    observed_at: str,
    signer: Ed25519PrivateKey | None,
    key_id: str,
    dep: str,
) -> dict[str, Any]:
    fields = dict(body)
    if signer is not None:
        fields["signature"] = _sign(signer, key_id, NP.record_signing_payload(fields))
    return {
        "runtime_observation_envelope_id": f"RUNTIME-OBSERVATION-{kind.upper()}",
        "observation_outcome": "OBSERVED",
        "observed_at": observed_at,
        "target_identity": {
            "deployment_declaration_ref": {"kind": "runtime_deployment_declaration", "id": dep}
        },
        "boundary": {"permitted_fields": sorted(fields), "redaction_fields": []},
        "observed_fields": fields,
        "observed_content_fingerprint": NP.observed_content_fingerprint(fields),
    }


def _world(**over: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    npd = _npd()
    common = {
        "runtime_id": npd["runtime_id"],
        "run_id": "run-0001",
        "natural_path_declaration_id": npd["natural_path_declaration_id"],
        "natural_path_declaration_generation": npd["generation"],
    }
    launch_body = {
        "record_kind": "launch",
        "issuer_id": "KEY-LAUNCHER-EXAMPLE",
        "launch_path_id": "launch:example-nightly-timer",
        "launched_at": "2027-01-10T01:30:00Z",
        **common,
    }
    exec_body = {
        "record_kind": "execution",
        "issuer_id": "KEY-RUNNER-EXAMPLE",
        "started_at": "2027-01-10T01:30:05Z",
        "ended_at": "2027-01-10T01:55:00Z",
        "effective_code_ref": "git:" + "a" * 40,
        "effective_config_ref": "sha256:" + "3" * 64,
        "result": "SUCCEEDED",
        **common,
    }
    launch_body.update(over.pop("launch_body", {}))
    exec_body.update(over.pop("exec_body", {}))
    grounding = {
        "natural_path_declaration": npd,
        "launcher_deployment_declaration": _dep(LAUNCH_DEP, "sha256:" + "a" * 64, 0),
        "runner_deployment_declaration": _dep(RUN_DEP, "sha256:" + "b" * 64, 2),
        "launch_envelope": _envelope(
            "launch",
            npd,
            launch_body,
            "2027-01-10T02:20:00Z",
            over.pop("launch_signer", LAUNCHER),
            over.pop("launch_key_id", "KEY-LAUNCHER-EXAMPLE"),
            over.pop("launch_dep", LAUNCH_DEP),
        ),
        "execution_envelope": _envelope(
            "execution",
            npd,
            exec_body,
            "2027-01-10T02:30:00Z",
            RUNNER,
            "KEY-RUNNER-EXAMPLE",
            RUN_DEP,
        ),
    }
    anchor = {
        "human_authority_signing_key": HUMAN_KEY,
        "current_ids": {
            "natural_path_declaration_id": npd["natural_path_declaration_id"],
            "launcher_deployment_declaration_id": LAUNCH_DEP,
            "runner_deployment_declaration_id": RUN_DEP,
        },
    }
    return grounding, anchor


def test_a_genuine_grounding_shows_the_natural_path_at_the_kernels_own_observation_instant() -> (
    None
):
    g, a = _world()
    got = NP.verify_natural_path_grounding(g, a)
    assert got["predicate"] == NP.SHOWN, got["reasons"]
    assert got["admitted_instant"] == "2027-01-10T02:30:00Z"
    assert got["verified_by_kernel"]["run_id"] == "run-0001"
    assert got["premised_by_human"]["signs_only_registered_launches"] is True


def test_the_heaviest_counterexample_a_consistent_launch_record_put_there_by_hand() -> None:
    """Right deployment, consistent body, run id, times and fingerprint -- but no launcher signature."""
    g, a = _world(launch_signer=None)
    got = NP.verify_natural_path_grounding(g, a)
    assert got["predicate"] == NP.NOT_SHOWN
    assert (
        "FIELDS_WITHHELD:launch" in got["reasons"]
        or "RECORD_NOT_SIGNED_BY_ITS_PARTY:launch" in got["reasons"]
    )
    # signed, but by a key the declaration does not name for the launcher (the runner's, a stranger's)
    for signer, kid in ((RUNNER, "KEY-RUNNER-EXAMPLE"), (STRANGER, "KEY-LAUNCHER-EXAMPLE")):
        g, a = _world(launch_signer=signer, launch_key_id=kid)
        assert (
            "RECORD_NOT_SIGNED_BY_ITS_PARTY:launch"
            in NP.verify_natural_path_grounding(g, a)["reasons"]
        )


def test_a_key_carried_by_the_record_or_the_caller_is_never_used() -> None:
    g, a = _world()
    body = g["launch_envelope"]["observed_fields"]
    body["signing_key"] = _public(STRANGER, "KEY-LAUNCHER-EXAMPLE")
    body["signature"] = _sign(STRANGER, "KEY-LAUNCHER-EXAMPLE", NP.record_signing_payload(body))
    g["launch_envelope"]["observed_content_fingerprint"] = NP.observed_content_fingerprint(body)
    assert (
        "RECORD_NOT_SIGNED_BY_ITS_PARTY:launch" in NP.verify_natural_path_grounding(g, a)["reasons"]
    )
    # a self-chosen Human key with a self-signed declaration: the anchor's key decides
    g, a = _world()
    a["human_authority_signing_key"] = _public(STRANGER, "KEY-HUMAN-EXAMPLE")
    assert "DECLARATION_NOT_HUMAN_SIGNED" in NP.verify_natural_path_grounding(g, a)["reasons"]


@pytest.mark.parametrize(
    "breaks,reason",
    [
        (
            lambda g, a: a["current_ids"].update(
                natural_path_declaration_id="NATURAL-PATH-DECLARATION-" + "0" * 64
            ),
            "DECLARATION_NOT_CURRENT",
        ),
        (
            lambda g, a: g["runner_deployment_declaration"].update(generation=1),
            "DEPLOYMENT_NOT_AS_DECLARED:runner",
        ),
        (
            lambda g, a: a["current_ids"].update(runner_deployment_declaration_id=LAUNCH_DEP),
            "DEPLOYMENT_NOT_CURRENT:runner",
        ),
        (
            lambda g, a: g["execution_envelope"].update(observation_outcome="TIMEOUT"),
            "ENVELOPE_NOT_OBSERVED:execution",
        ),
        (
            lambda g, a: g["execution_envelope"]["target_identity"][
                "deployment_declaration_ref"
            ].update(id=LAUNCH_DEP),
            "ENVELOPE_FROM_ANOTHER_DEPLOYMENT:execution",
        ),
        (
            lambda g, a: g["execution_envelope"].update(
                observed_content_fingerprint="sha256:" + "9" * 64
            ),
            "CONTENT_FINGERPRINT_MISMATCH:execution",
        ),
        (
            lambda g, a: g["execution_envelope"]["boundary"].update(redaction_fields=["run_id"]),
            "FIELDS_WITHHELD:execution",
        ),
        (
            lambda g, a: g["launch_envelope"].update(observed_at="2027-01-10T02:40:00Z"),
            "LAUNCH_OBSERVED_AFTER_EXECUTION",
        ),
    ],
)
def test_every_runtime_handed_fact_is_recomputed(breaks: Any, reason: str) -> None:
    g, a = _world()
    breaks(g, a)
    got = NP.verify_natural_path_grounding(g, a)
    assert got["predicate"] == NP.NOT_SHOWN and reason in got["reasons"], got["reasons"]


def test_a_signature_cannot_be_moved_to_another_generation_runtime_or_run() -> None:
    for field, value in (
        ("natural_path_declaration_generation", 1),
        ("runtime_id", "runtime:example-other"),
        ("natural_path_declaration_id", "NATURAL-PATH-DECLARATION-" + "0" * 64),
    ):
        g, a = _world(exec_body={field: value})
        assert "RECORD_NOT_BOUND:execution" in NP.verify_natural_path_grounding(g, a)["reasons"]


def test_the_stage_one_counterexamples_hold_through_this_path_and_a_failed_run_is_shown() -> None:
    g, a = _world(launch_body={"launch_path_id": "launch:manual"})
    assert "LAUNCH_PATH_NOT_REGISTERED:launch" in NP.verify_natural_path_grounding(g, a)["reasons"]
    g, a = _world(
        launch_body={"launched_at": "2027-01-01T01:30:00Z"},
        exec_body={"started_at": "2027-01-01T01:30:05Z", "ended_at": "2027-01-01T01:55:00Z"},
    )
    assert "RUN_TOO_OLD" in NP.verify_natural_path_grounding(g, a)["reasons"]
    g, a = _world(launch_body={"run_id": "run-0000"})
    assert "RUN_ID_MISMATCH" in NP.verify_natural_path_grounding(g, a)["reasons"]
    g, a = _world(exec_body={"result": "FAILED"})
    got = NP.verify_natural_path_grounding(g, a)
    assert got["predicate"] == NP.SHOWN and got["verified_by_kernel"]["result"] == "FAILED"


def test_a_declaration_outside_its_window_or_not_active_at_the_instant() -> None:
    g, a = _world()
    npd = _npd(valid_until="2027-01-05T00:00:00Z")
    g["natural_path_declaration"] = npd
    a["current_ids"]["natural_path_declaration_id"] = npd["natural_path_declaration_id"]
    got = NP.verify_natural_path_grounding(copy.deepcopy(g), a)
    assert "DECLARATION_OUT_OF_WINDOW" in got["reasons"]
