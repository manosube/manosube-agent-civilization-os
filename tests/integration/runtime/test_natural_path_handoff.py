"""Issue #128 stage 2b: the Runtime natural-path handoff, end to end through the real Store, a fresh
Boot and the real Evidence owner, on a fictional runtime.

E4 is derived only through the handoff; the generic entry refuses a natural-path grounding even
when the whole set is self-consistent under a self-chosen key; a declaration pointer that is not
current is held in NEW mode; a later rotation does not change a REPRODUCE; the Evidence timestamp is
the execution envelope's own observed_at, so re-deriving later never makes it newer; a FAILED
natural run is E4 too."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
import pytest
from tests.evidence_helpers import RECORDED_AT, change_free_verification_evidence_request
from tests.fixtures.product_binding import human_authority_signing_key
from tests.fixtures.runtime_world import (
    bound,
    boundary_for,
    canonical_signing_private_key,
    commit_records,
    commit_target_identity,
)

from manosube_agent_civilization.boot import boot_project
from manosube_agent_civilization.evidence import derive_evidence, natural_path as NP
from manosube_agent_civilization.evidence.errors import EvidenceError
from manosube_agent_civilization.runtime import (
    natural_path_declaration as N,
    natural_path_handoff as H,
)
from manosube_agent_civilization.runtime.engine import derive_runtime_observation_envelope
from manosube_agent_civilization.runtime.errors import RuntimeRequirementError
from manosube_agent_civilization.runtime.identity import (
    runtime_observation_boundary_fingerprint,
    runtime_observation_request_identity,
    runtime_observed_content_fingerprint,
    runtime_target_fingerprint,
)

LAUNCH_AT, START_AT, END_AT = "2026-08-30T09:00:00Z", "2026-08-30T09:00:05Z", "2026-08-30T09:40:00Z"
LAUNCH_SEEN, EXEC_SEEN = "2026-08-30T09:50:00Z", RECORDED_AT  # the Kernel's own observations
DECLARED = "2026-08-01T00:00:00Z"


def _key(seed: int) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(bytes([seed]) * 32)


LAUNCHER, RUNNER = _key(21), _key(22)


def _pub(priv: Ed25519PrivateKey, key_id: str) -> dict[str, Any]:
    raw = priv.public_key().public_bytes(encoding=Encoding.Raw, format=PublicFormat.Raw)
    return {"algorithm": "ed25519", "key_id": key_id, "public_key": raw.hex()}


@pytest.fixture
def world(tmp_path: Path) -> dict[str, Any]:
    store, ctx = bound(tmp_path)
    boot = boot_project(
        store, project_id=ctx["project_id"], project_binding_id=ctx["project_binding_id"]
    )
    w = {
        "store": store,
        "project_id": ctx["project_id"],
        "binding_id": ctx["project_binding_id"],
        "authority": dict(boot.human_authority_ref),
    }
    w["launcher_target"] = commit_target_identity(
        store,
        w["project_id"],
        w["binding_id"],
        w["authority"],
        deployment_id="example-scheduler",
        instance_identity="scheduler-1",
        declared_at=DECLARED,
    )
    w["runner_target"] = commit_target_identity(
        store,
        w["project_id"],
        w["binding_id"],
        w["authority"],
        deployment_id="example-runner",
        instance_identity="runner-1",
        declared_at=DECLARED,
    )
    w["npd"] = _commit_npd(w)
    return w


def _dep_ref(w: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
    dep = w["store"].resolve_record(
        w["project_id"],
        "runtime_deployment_declaration",
        target["deployment_declaration_ref"]["id"],
    )
    return {
        "id": dep["runtime_deployment_declaration_id"],
        "semantic_fingerprint": dep["runtime_deployment_declaration_semantic_fingerprint"],
        "generation": dep["generation"],
    }


def _npd_body(
    w: dict[str, Any],
    *,
    generation: int = 0,
    predecessor: dict[str, Any] | None = None,
    declared_at: str = DECLARED,
) -> dict[str, Any]:
    d: dict[str, Any] = {
        "schema_version": "0.1",
        "project_id": w["project_id"],
        "project_binding_ref": {"kind": "project_binding", "id": w["binding_id"]},
        "runtime_id": "runtime:example-nightly",
        "launcher": {
            "deployment_declaration": _dep_ref(w, w["launcher_target"]),
            "signing_key": _pub(LAUNCHER, "KEY-EXAMPLE-LAUNCHER"),
        },
        "runner": {
            "deployment_declaration": _dep_ref(w, w["runner_target"]),
            "signing_key": _pub(RUNNER, "KEY-EXAMPLE-RUNNER"),
        },
        "launch_path_ids": ["launch:example-nightly-timer"],
        "key_custody": {
            "launcher": "scheduler service only",
            "runner": "runner service only",
            "signs_only_registered_launches": True,
        },
        "freshness": {"max_run_age_seconds": 129600, "max_fetch_age_seconds": 7200},
        "human_authority_ref": w["authority"],
        "status": "ACTIVE",
        "declared_at": declared_at,
        "valid_from": "2026-01-01T00:00:00Z",
        "valid_until": "2026-12-31T23:59:59Z",
        "generation": generation,
        "predecessor_ref": None
        if predecessor is None
        else {"kind": "natural_path_declaration", "id": predecessor["natural_path_declaration_id"]},
    }
    d["natural_path_declaration_id"] = N.natural_path_declaration_id(d)
    d["natural_path_declaration_semantic_fingerprint"] = (
        N.natural_path_declaration_semantic_fingerprint(d)
    )
    d["signature"] = {
        "algorithm": "ed25519",
        "key_id": str(human_authority_signing_key()["key_id"]),
        "value": canonical_signing_private_key()
        .sign(N.natural_path_declaration_signing_payload(d))
        .hex(),
    }
    return d


def _commit_npd(w: dict[str, Any], **kw: Any) -> dict[str, Any]:
    d = _npd_body(w, **kw)
    N.commit_natural_path_declaration(
        w["store"], w["project_id"], d, committed_at="2026-08-01T01:00:00Z"
    )
    return d


def _envelope(
    w: dict[str, Any],
    kind: str,
    target: dict[str, Any],
    body: dict[str, Any],
    seen: str,
    signer: Ed25519PrivateKey | None,
    key_id: str,
    tx: str,
) -> dict[str, Any]:
    fields = dict(body)
    if signer is not None:
        fields["signature"] = {
            "algorithm": "ed25519",
            "key_id": key_id,
            "value": signer.sign(NP.record_signing_payload(fields)).hex(),
        }
    boundary = boundary_for(permitted_fields=sorted(fields))
    tfp, bfp = (
        runtime_target_fingerprint(target),
        runtime_observation_boundary_fingerprint(boundary),
    )
    env = derive_runtime_observation_envelope(
        project_id=w["project_id"],
        target_identity=target,
        target_fingerprint=tfp,
        boundary=boundary,
        boundary_fingerprint=bfp,
        observation_request_identity=runtime_observation_request_identity(tfp, bfp, seen),
        observed_at=seen,
        observation_outcome="OBSERVED",
        observed_fields=fields,
        observed_content_fingerprint=runtime_observed_content_fingerprint(fields),
        adapter_identity={"adapter_kind": "example", "adapter_version": "1"},
        human_authority_ref=w["authority"],
    )
    commit_records(
        w["store"],
        w["project_id"],
        w["store"].load_current(w["project_id"]),
        tx,
        [("runtime_observation_envelope", env["runtime_observation_envelope_id"], env)],
    )
    return env


def _records(
    w: dict[str, Any],
    *,
    launch_signer: Ed25519PrivateKey | None = LAUNCHER,
    result: str = "SUCCEEDED",
    npd: dict[str, Any] | None = None,
    tag: str = "1",
) -> tuple[dict[str, Any], dict[str, Any]]:
    npd = npd or w["npd"]
    common = {
        "runtime_id": "runtime:example-nightly",
        "run_id": "run-0001",
        "natural_path_declaration_id": npd["natural_path_declaration_id"],
        "natural_path_declaration_generation": npd["generation"],
    }
    launch = _envelope(
        w,
        "launch",
        w["launcher_target"],
        {
            "record_kind": "launch",
            "issuer_id": "KEY-EXAMPLE-LAUNCHER",
            "launch_path_id": "launch:example-nightly-timer",
            "launched_at": LAUNCH_AT,
            **common,
        },
        LAUNCH_SEEN,
        launch_signer,
        "KEY-EXAMPLE-LAUNCHER",
        f"TX-NP-LAUNCH-{tag}",
    )
    execution = _envelope(
        w,
        "execution",
        w["runner_target"],
        {
            "record_kind": "execution",
            "issuer_id": "KEY-EXAMPLE-RUNNER",
            "started_at": START_AT,
            "ended_at": END_AT,
            "effective_code_ref": "git:" + "a" * 40,
            "effective_config_ref": "sha256:" + "3" * 64,
            "result": result,
            **common,
        },
        EXEC_SEEN,
        RUNNER,
        "KEY-EXAMPLE-RUNNER",
        f"TX-NP-EXEC-{tag}",
    )
    return launch, execution


def _request(
    w: dict[str, Any],
    launch: dict[str, Any],
    execution: dict[str, Any],
    npd: dict[str, Any] | None = None,
) -> dict[str, Any]:
    raw = change_free_verification_evidence_request(provenance=None, recorded_at=EXEC_SEEN)
    req = json.loads(json.dumps(raw).replace("PRJ-0001", w["project_id"]))
    req["natural_path_ref"] = {
        "natural_path_declaration_id": (npd or w["npd"])["natural_path_declaration_id"],
        "launch_envelope_id": launch["runtime_observation_envelope_id"],
        "execution_envelope_id": execution["runtime_observation_envelope_id"],
    }
    return req


def _derive(w: dict[str, Any], req: dict[str, Any], mode: str = H.NEW) -> dict[str, Any]:
    return H.route_natural_path_to_evidence(w["store"], w["project_id"], req, mode=mode)


def test_the_handoff_derives_e4_recorded_at_the_kernels_own_observation(
    world: dict[str, Any],
) -> None:
    launch, execution = _records(world)
    ev = _derive(world, _request(world, launch, execution))
    assert ev["evidence_level"] == "E4" and ev["timestamp"] == EXEC_SEEN
    prov = ev["natural_path_provenance"]
    assert (
        prov["admitted_instant"] == EXEC_SEEN
        and prov["premised_by_human"]["signs_only_registered_launches"]
    )
    assert prov["verified_by_kernel"]["run_id"] == "run-0001"
    # reproducing it later gives the same Evidence -- same id, same timestamp: never newer
    again = _derive(world, _request(world, launch, execution), mode=H.REPRODUCE)
    assert again["evidence_id"] == ev["evidence_id"] and again["timestamp"] == EXEC_SEEN


def test_the_heaviest_counterexample_end_to_end(world: dict[str, Any]) -> None:
    launch, execution = _records(world, launch_signer=None)
    with pytest.raises(EvidenceError, match="not shown"):
        _derive(world, _request(world, launch, execution))


def test_the_generic_entry_never_yields_e4_even_for_a_self_consistent_set(
    world: dict[str, Any],
) -> None:
    launch, execution = _records(world)
    req = _request(world, launch, execution)
    grounding = {
        "natural_path_declaration": world["npd"],
        "launch_envelope": launch,
        "execution_envelope": execution,
    }
    req.pop("natural_path_ref")
    req["natural_path_grounding"] = grounding
    with pytest.raises(EvidenceError, match="only through the Runtime natural-path handoff"):
        derive_evidence(req)


def test_a_failed_natural_run_is_e4(world: dict[str, Any]) -> None:
    launch, execution = _records(world, result="FAILED")
    ev = _derive(world, _request(world, launch, execution))
    assert (
        ev["evidence_level"] == "E4"
        and ev["natural_path_provenance"]["verified_by_kernel"]["result"] == "FAILED"
    )


def test_new_requires_current_reproduce_requires_in_force_at_observed_at(
    world: dict[str, Any],
) -> None:
    launch, execution = _records(world)
    first = _derive(world, _request(world, launch, execution))
    # a rotation declared after the observation: the old generation is no longer current (NEW held),
    # but it was in force at observed_at, so a REPRODUCE still gives the same Evidence
    _commit_npd(world, generation=1, predecessor=world["npd"], declared_at="2026-09-15T00:00:00Z")
    with pytest.raises(RuntimeRequirementError, match="not its chain's current generation"):
        _derive(world, _request(world, launch, execution))
    assert (
        _derive(world, _request(world, launch, execution), mode=H.REPRODUCE)["evidence_id"]
        == first["evidence_id"]
    )


def test_a_declaration_succeeded_before_the_observation_is_held_even_in_reproduce(
    world: dict[str, Any],
) -> None:
    launch, execution = _records(world)
    _commit_npd(world, generation=1, predecessor=world["npd"], declared_at="2026-08-20T00:00:00Z")
    with pytest.raises(RuntimeRequirementError, match="not established as in force"):
        _derive(world, _request(world, launch, execution), mode=H.REPRODUCE)


def test_a_recorded_at_other_than_the_observation_is_refused(world: dict[str, Any]) -> None:
    launch, execution = _records(world)
    req = _request(world, launch, execution)
    req["recorded_at"] = "2026-08-31T00:00:00Z"
    with pytest.raises(EvidenceError, match="recorded at the Kernel's own observation"):
        _derive(world, req)


def test_no_public_entry_accepts_a_caller_chosen_trust_root(world: dict[str, Any]) -> None:
    """Structural review of 382908b: a complete, self-consistent grounding under a key the caller
    chose, with an anchor naming it, offered to the public derivation entry and to the generic
    handoff -- neither has a parameter to take the anchor, and a grounding inside the request is
    refused. The Store-and-Boot route still derives E4."""
    from manosube_agent_civilization.runtime import route_runtime_observation_to_evidence

    launch, execution = _records(world)
    forged_key = Ed25519PrivateKey.from_private_bytes(bytes([99]) * 32)
    npd = dict(world["npd"])
    npd["signature"] = {
        "algorithm": "ed25519",
        "key_id": npd["signature"]["key_id"],
        "value": forged_key.sign(N.natural_path_declaration_signing_payload(npd)).hex(),
    }
    anchor = {
        "human_authority_signing_key": _pub(forged_key, npd["signature"]["key_id"]),
        "current_ids": {"natural_path_declaration_id": npd["natural_path_declaration_id"]},
    }
    grounding = {
        "natural_path_declaration": npd,
        "launch_envelope": launch,
        "execution_envelope": execution,
    }
    req = _request(world, launch, execution)
    req.pop("natural_path_ref")
    with pytest.raises(TypeError):
        derive_evidence(req, natural_path_anchor=anchor)  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        route_runtime_observation_to_evidence(  # type: ignore[call-arg]
            world["store"], None, world["project_id"], req, natural_path=(grounding, anchor)
        )
    req["natural_path_grounding"] = grounding
    with pytest.raises(EvidenceError, match="only through the Runtime natural-path handoff"):
        derive_evidence(req)
    assert _derive(world, _request(world, launch, execution))["evidence_level"] == "E4"
