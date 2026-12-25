"""Issue #128 stage 2c: Reflow re-derives natural-path (E4) Evidence through the Runtime handoff, end to
end through the real Store, a fresh Boot, the real Closure Evaluation and the real commit, on a
fictional runtime.

The canonical Reflow re-derives every natural-path request in REPRODUCE mode and hands the records to
the evaluation by an internal path; the public evaluation, the public Sufficiency evaluation, the
public terminal-reason resolver and the generic deriver hold such a request; the public committer
refuses a transition that persists or rests on E4. Every path -- closure evaluation, terminal reason,
persistence -- yields the same Evidence ID and the same instant the handoff first derived."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from tests import reflow_helpers as RH
from tests.difference_helpers import objective_revision
from tests.evidence_helpers import observation_evidence_request, sufficiency_request
from tests.fixtures import natural_path_world as W, product_binding as pb
from tests.state_helpers import SCHEMA_ROOT, genesis_source_snapshot_records, initial_state

from manosube_agent_civilization.authority.identity import rule_id
from manosube_agent_civilization.binding.route import bind_project
from manosube_agent_civilization.boot import boot_project
from manosube_agent_civilization.evidence import derive_evidence, evaluate_sufficiency
from manosube_agent_civilization.evidence.engine import (
    NATURAL_PATH_REF_KEY,
    _NaturalPathReproductions,
    resolve_terminal_reason_evidence,
)
from manosube_agent_civilization.evidence.errors import NaturalPathReproductionHeld
from manosube_agent_civilization.evidence.sufficiency import _evaluate_sufficiency
from manosube_agent_civilization.reflow.closure import _evaluate_closure, evaluate_closure
from manosube_agent_civilization.reflow.commit import commit_reflow
from manosube_agent_civilization.reflow.errors import ReflowValidationError
from manosube_agent_civilization.reflow.route import reflow
from manosube_agent_civilization.runtime import natural_path_handoff as H
from manosube_agent_civilization.store import FileStateStore

PROJECT_ID = "PRJ-0001"  # the Project every Reflow fixture's Difference is about
REFLOW_INSTANT = "2026-08-30T12:00:00Z"
HUMAN = {"kind": "human_authority", "id": "AUTH-0001"}


@pytest.fixture
def world(tmp_path: Path) -> dict[str, Any]:
    """A Project bound under a Human key, carrying the natural-path world, advanced to a State a
    Reflow fixture's Difference can close against."""

    store = FileStateStore(tmp_path / "backend", schema_root=SCHEMA_ROOT)
    genesis = deepcopy(initial_state())
    genesis["objective_revision_id"] = objective_revision()["objective_revision_id"]
    rule = pb.authority_rule()
    rule.pop("authority_rule_id")
    rule["project_id"] = PROJECT_ID
    rule["scope"]["repository"] = PROJECT_ID
    rule["declared_by"] = dict(HUMAN)
    rule["authority_rule_id"] = rule_id(rule)
    kwargs = pb.bind_project_kwargs()
    kwargs.update(
        project_id=PROJECT_ID,
        objective_revision=objective_revision(),
        authority_rule=rule,
        authority_policy_ref={"kind": "authority_rule", "id": rule["authority_rule_id"]},
        genesis_state=genesis,
        human_authority_ref=dict(HUMAN),
    )
    bound = bind_project(
        store,
        **kwargs,
        additional_genesis_records=[
            *genesis_source_snapshot_records(genesis),
            ("source_snapshot", RH.REAL_SNAPSHOT_RECORD["source_snapshot_id"], RH.REAL_SNAPSHOT_RECORD),
        ],
        schema_root=SCHEMA_ROOT,
    )
    boot = boot_project(
        store, project_id=PROJECT_ID, project_binding_id=bound["project_binding_id"]
    )
    return W.natural_path_world(
        store, PROJECT_ID, bound["project_binding_id"], dict(boot.human_authority_ref)
    )


def _ready(w: dict[str, Any]) -> dict[str, Any]:
    store, current = w["store"], w["store"].load_current(PROJECT_ID)
    while current["state_revision"] <= RH.AFTER_REVISION or (
        current["semantic_state"]["code"]["status"] != "KNOWN"
    ):
        semantic = deepcopy(current["semantic_state"])
        semantic["code"]["status"] = "KNOWN"
        successor, event = RH._advanced_project_state(current, next_semantic_state=semantic)
        store.commit(
            PROJECT_ID, current["state_revision"], current["semantic_fingerprint"], successor, event
        )
        current = successor
    return {"revision": current["state_revision"], "fingerprint": current["semantic_fingerprint"]}


def _natural_request(w: dict[str, Any], launch: dict[str, Any], execution: dict[str, Any]) -> dict[str, Any]:
    request = RH.closure_change_free_evidence_request(provenance=None)
    request[NATURAL_PATH_REF_KEY] = W.natural_path_ref(w, launch, execution)
    return request


def _first_derivation(w: dict[str, Any], **run: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    launch, execution = W.run_records(w, **run)
    request = _natural_request(w, launch, execution)
    return request, H.route_natural_path_to_evidence(w["store"], PROJECT_ID, request, mode=H.NEW)


def _closure_request(w: dict[str, Any], request: dict[str, Any], record: dict[str, Any]) -> dict[str, Any]:
    difference = RH.fixture_difference()
    return RH.candidate_closure_request(
        difference,
        RH.fixture_policy(difference),
        current_state=_ready(w),
        change_free_evidence=(request, record),
    )


def _reflow(w: dict[str, Any], closure_request: dict[str, Any], **kw: Any) -> dict[str, Any]:
    difference = closure_request["difference"]
    return reflow(
        w["store"],
        project_id=PROJECT_ID,
        previous_event_id=difference["genesis_event_ref"]["id"],
        genesis_lifecycle_event=RH.fixture_genesis_lifecycle_event(difference),
        event_revision=1,
        closure_request=closure_request,
        observation_refs=kw.pop(
            "observation_refs", (closure_request.get("reobservation") or {}).get("after_observation_refs", [])
        ),
        reflow_instant=REFLOW_INSTANT,
        **kw,
    )


def test_e4_reaches_closure_and_persistence_with_the_same_id_and_instant(
    world: dict[str, Any],
) -> None:
    request, first = _first_derivation(world)
    result = _reflow(world, _closure_request(world, request, first))
    assert result["decision"]["to_status"] == "CLOSED"
    assert result["evaluation"]["change_free_verification_evidence_refs"] == [
        {"kind": "observation_evidence", "id": first["evidence_id"]}
    ]
    persisted = world["store"].resolve_record(PROJECT_ID, "observation_evidence", first["evidence_id"])
    assert persisted == first and persisted["evidence_level"] == "E4"
    assert persisted["timestamp"] == W.EXEC_SEEN
    assert result["committed_state"]["semantic_state"]["open_differences"] == []


def test_a_rotation_after_the_observation_does_not_change_the_reproduction(
    world: dict[str, Any],
) -> None:
    request, first = _first_derivation(world)
    W.commit_npd(world, generation=1, predecessor=world["npd"], declared_at="2026-09-15T00:00:00Z")
    result = _reflow(world, _closure_request(world, request, first))
    assert result["decision"]["to_status"] == "CLOSED"
    assert world["store"].resolve_record(PROJECT_ID, "observation_evidence", first["evidence_id"]) == first


def test_a_declaration_succeeded_before_the_observation_is_held_and_nothing_commits(
    world: dict[str, Any],
) -> None:
    request, first = _first_derivation(world)
    closure_request = _closure_request(world, request, first)
    W.commit_npd(world, generation=1, predecessor=world["npd"], declared_at="2026-08-20T00:00:00Z")
    before = world["store"].load_current(PROJECT_ID)
    closure_request["current_state"] = {
        "revision": before["state_revision"],
        "fingerprint": before["semantic_fingerprint"],
    }
    with pytest.raises(NaturalPathReproductionHeld, match="not established as in force"):
        _reflow(world, closure_request)
    assert world["store"].load_current(PROJECT_ID) == before


def test_e4_as_a_terminal_reason_resolves_and_persists_through_the_same_handoff(
    world: dict[str, Any],
) -> None:
    from tests.unit.reflow.test_route_composition import (
        BLOCKER_KWARGS,
        NEXT_OBSERVATION_REF,
        _blocker_condition,
        _blocker_scope,
    )

    request, first = _first_derivation(world, result="FAILED")
    _ready(world)
    difference = RH.fixture_difference()
    closure_request = RH.base_closure_request(difference, RH.fixture_policy(difference))
    closure_request["terminal_reason_evidence_refs"] = [
        {"kind": "observation_evidence", "id": first["evidence_id"]}
    ]
    closure_request["terminal_reason_evidence_requests"] = [request]
    # the before Observation names its own Observation Evidence; persisted alongside, provenance only
    provenance_only = observation_evidence_request(
        observation=deepcopy(request["observation_request"]),
        difference=deepcopy(request["difference_request"]),
    )
    result = _reflow(
        world,
        closure_request,
        observation_refs=[],
        provenance_only_evidence_requests=[provenance_only],
        blocker_scope=_blocker_scope(difference),
        blocker_resolution_condition=_blocker_condition(difference),
        next_observation_ref=NEXT_OBSERVATION_REF,
        **BLOCKER_KWARGS,
    )
    assert result["decision"]["to_status"] == "BLOCKED"
    assert result["evaluation"]["terminal_reason_evidence_refs"][0]["id"] == first["evidence_id"]
    assert world["store"].resolve_record(PROJECT_ID, "observation_evidence", first["evidence_id"]) == first


def test_a_failed_natural_run_never_verifies_a_closure(world: dict[str, Any]) -> None:
    request, first = _first_derivation(world, result="FAILED")
    closure_request = _closure_request(world, request, first)
    evaluation = _evaluate_closure(
        {
            **closure_request,
            "proposed_terminal_status": "RETAINED",
            "terminal_reason_evidence_refs": [
                {"kind": "observation_evidence", "id": first["evidence_id"]}
            ],
            "terminal_reason_evidence_requests": [request],
        },
        natural_path_reproductions=_NaturalPathReproductions([(request, first)]),
    )
    assert evaluation["gate_results"]["G8"] == "FAIL"
    assert any("NATURAL_RUN_DID_NOT_SUCCEED" in reason for reason in evaluation["failure_reasons"])
    before = world["store"].load_current(PROJECT_ID)
    with pytest.raises(ReflowValidationError, match="must propose BLOCKED or RETAINED"):
        _reflow(world, closure_request)
    assert world["store"].load_current(PROJECT_ID) == before


def test_every_public_entry_holds_a_natural_path_request(world: dict[str, Any]) -> None:
    request, first = _first_derivation(world)
    closure_request = _closure_request(world, request, first)
    with pytest.raises(NaturalPathReproductionHeld):
        derive_evidence(request)
    with pytest.raises(NaturalPathReproductionHeld, match="held, not evaluated"):
        evaluate_closure(closure_request)
    difference = closure_request["difference"]
    with pytest.raises(NaturalPathReproductionHeld):
        evaluate_sufficiency(
            sufficiency_request(
                difference_id=difference["difference_id"],
                policy=closure_request["policy"],
                evidence_requests=[request],
            )
        )
    with pytest.raises(NaturalPathReproductionHeld):
        resolve_terminal_reason_evidence(
            [{"kind": "observation_evidence", "id": first["evidence_id"]}],
            [request],
            difference=difference,
        )
    # the internal Sufficiency path counts exactly the reproduced record
    wrapper = _evaluate_sufficiency(
        sufficiency_request(
            difference_id=difference["difference_id"],
            policy=closure_request["policy"],
            evidence_requests=[request],
        ),
        natural_path_reproductions=_NaturalPathReproductions([(request, first)]),
    )
    assert wrapper["evidence_sufficiency_result"]["difference_ref"]["id"] == difference["difference_id"]


def test_a_reproduction_is_bound_to_its_own_request_and_difference(world: dict[str, Any]) -> None:
    request, first = _first_derivation(world)
    reproductions = _NaturalPathReproductions([(request, first)])
    assert reproductions.reproduce(request) == first
    # another request (another instant) has no reproduction -- held
    other = deepcopy(request)
    other["recorded_at"] = "2026-08-30T10:00:01Z"
    with pytest.raises(NaturalPathReproductionHeld, match="no natural-path reproduction"):
        reproductions.reproduce(other)
    # a record paired with a request it was not derived from -- held at construction
    with pytest.raises(NaturalPathReproductionHeld):
        _NaturalPathReproductions([(other, first)])
    elsewhere = deepcopy(request)
    elsewhere[NATURAL_PATH_REF_KEY]["execution_envelope_id"] = "ROE-" + "0" * 64
    with pytest.raises(NaturalPathReproductionHeld, match="another execution record"):
        _NaturalPathReproductions([(elsewhere, first)])
    # a record for another Difference
    another_difference = deepcopy(request)
    another_difference["difference_request"]["objective_revision"]["statement"] = "Another one."
    with pytest.raises(NaturalPathReproductionHeld, match="another Difference"):
        _NaturalPathReproductions([(another_difference, first)])
    # a record altered after derivation no longer hashes to its identity
    altered = deepcopy(first)
    altered["natural_path_provenance"]["verified_by_kernel"]["result"] = "SUCCEEDED"
    altered["natural_path_provenance"]["verified_by_kernel"]["run_id"] = "run-9999"
    with pytest.raises(NaturalPathReproductionHeld):
        _NaturalPathReproductions([(request, altered)])
    # and a generic (non-E4) record never stands in for one
    generic = derive_evidence(RH.closure_change_free_evidence_request())
    with pytest.raises(NaturalPathReproductionHeld, match="not natural-path Evidence"):
        _NaturalPathReproductions([(request, generic)])


def test_a_forged_natural_path_is_never_adopted_by_reflow(world: dict[str, Any]) -> None:
    request, first = _first_derivation(world)
    closure_request = _closure_request(world, request, first)
    # a run whose launch record is unsigned: the handoff does not show the natural path -- held
    launch, execution = W.run_records(world, launch_signer=None, tag="9")
    forged_request = _natural_request(world, launch, execution)
    forged = deepcopy(closure_request)
    forged["change_free_verification_evidence_requests"] = [forged_request]
    before = world["store"].load_current(PROJECT_ID)
    forged["current_state"] = {
        "revision": before["state_revision"],
        "fingerprint": before["semantic_fingerprint"],
    }
    with pytest.raises(NaturalPathReproductionHeld, match="not shown"):
        _reflow(world, forged)
    # a reproduction smuggled into the request is not a field the request may carry
    smuggled = deepcopy(closure_request)
    smuggled["_natural_path_reproductions"] = [first]
    with pytest.raises(ReflowValidationError):
        _reflow(world, smuggled)
    assert world["store"].load_current(PROJECT_ID) == before


def test_the_public_committer_never_commits_a_transition_resting_on_e4(world: dict[str, Any]) -> None:
    request, first = _first_derivation(world)
    result = _reflow(world, _closure_request(world, request, first))
    current = world["store"].load_current(PROJECT_ID)
    common = {
        "project_id": PROJECT_ID,
        "before_project_state": current,
        "next_semantic_state": current["semantic_state"],
        "reflow_instant": "2026-08-30T13:00:00Z",
    }
    # the E4 record itself
    with pytest.raises(ReflowValidationError, match="committed only by the canonical Reflow"):
        commit_reflow(
            world["store"],
            transaction_id="TX-FORGED-0001",
            evidence_refs=[],
            records=[("observation_evidence", first["evidence_id"], first)],
            **common,
        )
    # an Evaluation (here, the one already committed) naming E4 already in the Store
    evaluation = result["evaluation"]
    with pytest.raises(ReflowValidationError, match="committed only by the canonical Reflow"):
        commit_reflow(
            world["store"],
            transaction_id="TX-FORGED-0002",
            evidence_refs=[],
            records=[("closure_evaluation", evaluation["closure_evaluation_id"], evaluation)],
            **common,
        )
    # or only a State reference to it
    with pytest.raises(ReflowValidationError, match="committed only by the canonical Reflow"):
        commit_reflow(
            world["store"],
            transaction_id="TX-FORGED-0003",
            evidence_refs=[{"kind": "observation_evidence", "id": first["evidence_id"]}],
            **common,
        )
    assert world["store"].load_current(PROJECT_ID) == current


def test_a_stored_evaluation_resting_on_e4_is_refused_by_reference_too(
    world: dict[str, Any],
) -> None:
    """The same evaluation is judged the same whether it is inline or named from the Store."""

    request, first = _first_derivation(world)
    result = _reflow(world, _closure_request(world, request, first))
    current = world["store"].load_current(PROJECT_ID)
    common = {
        "project_id": PROJECT_ID,
        "before_project_state": current,
        "next_semantic_state": current["semantic_state"],
        "reflow_instant": "2026-08-30T13:00:00Z",
        "records": None,
    }
    evaluation = result["evaluation"]
    # the stored evaluation named by reference -- refused exactly as the inline body is
    with pytest.raises(ReflowValidationError, match="committed only by the canonical Reflow"):
        commit_reflow(
            world["store"],
            transaction_id="TX-BYREF-0001",
            evidence_refs=[{"kind": "closure_evaluation", "id": evaluation["closure_evaluation_id"]}],
            **common,
        )
    # nested: an inline record whose only E4 reach is a stored evaluation it names
    nested = {"note": {"rests_on": {"kind": "closure_evaluation", "id": evaluation["closure_evaluation_id"]}}}
    with pytest.raises(ReflowValidationError, match="committed only by the canonical Reflow"):
        commit_reflow(
            world["store"],
            transaction_id="TX-BYREF-0009",
            evidence_refs=[],
            **{**common, "records": [("closure_evaluation", "CLOSURE-EVAL-NESTED", nested)]},
        )
    assert world["store"].load_current(PROJECT_ID) == current


def test_a_closure_resting_on_e4_can_still_be_reopened(world: dict[str, Any]) -> None:
    """A REOPENED event names the evaluation it overturns without resting on it."""

    from manosube_agent_civilization.reflow.route import reopen

    request, first = _first_derivation(world)
    closure_request = _closure_request(world, request, first)
    closed = _reflow(world, closure_request)
    contradiction = next(
        ref for ref in closed["event"]["evidence_refs"] if ref["id"] != first["evidence_id"]
    )
    reopened = reopen(
        world["store"],
        project_id=PROJECT_ID,
        difference=closure_request["difference"],
        trigger="MATERIAL_CONTRADICTION",
        previous_event_id=closed["event"]["difference_event_id"],
        event_revision=2,
        next_observation_ref={"kind": "next_observation_request", "id": "OBS-REQ-" + "9" * 64},
        observation_refs=[],
        contradiction_evidence_refs=[contradiction],
        contradiction_refs=[{"kind": "material_contradiction", "id": "CONTRA-" + "5" * 64}],
        reflow_instant="2026-08-30T14:00:00Z",
    )
    assert reopened["decision"]["to_status"] == "REOPENED"


def test_a_reopen_resting_on_e4_as_its_contradiction_is_refused(world: dict[str, Any]) -> None:
    """Only the overturned evaluation is left unfollowed -- E4 named as contradiction is not."""

    from manosube_agent_civilization.reflow.route import reopen

    request, first = _first_derivation(world)
    closure_request = _closure_request(world, request, first)
    closed = _reflow(world, closure_request)
    before = world["store"].load_current(PROJECT_ID)
    with pytest.raises(ReflowValidationError, match="refused in a reopen"):
        reopen(
            world["store"],
            project_id=PROJECT_ID,
            difference=closure_request["difference"],
            trigger="MATERIAL_CONTRADICTION",
            previous_event_id=closed["event"]["difference_event_id"],
            event_revision=2,
            next_observation_ref={"kind": "next_observation_request", "id": "OBS-REQ-" + "9" * 64},
            observation_refs=[],
            contradiction_evidence_refs=[
                {"kind": "observation_evidence", "id": first["evidence_id"]}
            ],
            contradiction_refs=[{"kind": "material_contradiction", "id": "CONTRA-" + "5" * 64}],
            reflow_instant="2026-08-30T14:00:00Z",
        )
    assert world["store"].load_current(PROJECT_ID) == before
