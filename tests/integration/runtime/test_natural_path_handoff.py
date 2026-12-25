"""Issue #128 stage 2b: the Runtime natural-path handoff, end to end through the real Store, a fresh
Boot and the real Evidence owner, on a fictional runtime.

E4 is derived only through the handoff; the generic entry refuses a natural-path grounding even
when the whole set is self-consistent under a self-chosen key; a declaration pointer that is not
current is held in NEW mode; a later rotation does not change a REPRODUCE; the Evidence timestamp is
the execution envelope's own observed_at, so re-deriving later never makes it newer; a FAILED
natural run is E4 too."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest
from tests.fixtures.natural_path_world import (
    EXEC_SEEN,
    commit_npd as _commit_npd,
    natural_path_request as _request,
    natural_path_world,
    public_key as _pub,
    run_records as _records,
)
from tests.fixtures.runtime_world import bound

from manosube_agent_civilization.boot import boot_project
from manosube_agent_civilization.evidence import derive_evidence
from manosube_agent_civilization.evidence.errors import EvidenceError
from manosube_agent_civilization.runtime import (
    natural_path_declaration as N,
    natural_path_handoff as H,
)
from manosube_agent_civilization.runtime.errors import RuntimeRequirementError


@pytest.fixture
def world(tmp_path: Path) -> dict[str, Any]:
    store, ctx = bound(tmp_path)
    boot = boot_project(
        store, project_id=ctx["project_id"], project_binding_id=ctx["project_binding_id"]
    )
    return natural_path_world(
        store, ctx["project_id"], ctx["project_binding_id"], dict(boot.human_authority_ref)
    )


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
