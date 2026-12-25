"""Atomic State commit, via the existing Store -- never a second persistence owner.

``store.file_store.FileStateStore`` already implements Compare-And-Swap, idempotent
transaction replay, transaction-conflict rejection, staged atomic commit and crash
recovery. This module builds the two records that ``FileStateStore.commit`` takes --
the successor ``project_state`` and the ``state_transition`` lineage event that carries
it -- and hands them to the one shared atomic State-transition primitive
(:func:`~manosube_agent_civilization.store.commit.commit_state_transition`, Structural
Review Round 5-R1, Issue #51, P13-R5-R1) rather than calling ``FileStateStore.commit``
itself. This module owns Closure/Reflow transition-plan assembly only -- Binding's own
``declare_human_grant`` builds its own, unrelated transition plan and calls the identical
shared primitive, so exactly one module in the installed package ever calls
``FileStateStore.commit`` (``topology.py``'s own K-003/R-001 static scan). It mints nothing
the Store does not already validate, and it persists nothing outside the Store's own files.
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

from manosube_agent_civilization.observation.boundary import instant
from manosube_agent_civilization.state.fingerprint import fingerprint_semantic_state
from manosube_agent_civilization.store.commit import commit_state_transition

from .errors import ReflowValidationError, StaleReflowError
from .invariant_registry import mandatory_bindings_still_match

SCHEMA_VERSION = "0.1"


def build_state_transition(
    *,
    before_project_state: dict[str, Any],
    next_semantic_state: dict[str, Any],
    transaction_id: str,
    evidence_refs: list[Any],
    reflow_instant: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return ``(next_project_state, state_transition_event)``, both unvalidated.

    Neither record is schema-checked here: ``FileStateStore.commit`` re-derives and checks
    both (``_validate_state``, ``_verify_event``) before writing anything, and duplicating
    that check here would be a second, driftable copy of the one the Store already owns.
    """

    before = before_project_state
    next_fingerprint = fingerprint_semantic_state(next_semantic_state).as_dict()

    next_state_metadata = deepcopy(before["state_metadata"])
    next_state_metadata["recorded_at"] = reflow_instant

    next_project_state: dict[str, Any] = {
        "schema_version": before["schema_version"],
        "project_id": before["project_id"],
        "objective_revision_id": before["objective_revision_id"],
        "state_revision": before["state_revision"] + 1,
        "previous_state_fingerprint": before["semantic_fingerprint"],
        "semantic_state": next_semantic_state,
        "semantic_fingerprint": next_fingerprint,
        "state_metadata": next_state_metadata,
        "evidence_refs": list(evidence_refs),
        "lineage_head_ref": {"kind": "state_transition", "id": transaction_id},
    }

    state_transition_event: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "transaction_id": transaction_id,
        "event_type": "TRANSITION",
        "project_id": before["project_id"],
        "from_revision": before["state_revision"],
        "to_revision": next_project_state["state_revision"],
        "before_fingerprint": before["semantic_fingerprint"],
        "after_fingerprint": next_fingerprint,
        "after_state": next_project_state,
        "evidence_refs": list(evidence_refs),
        "committed_at": reflow_instant,
    }

    return next_project_state, state_transition_event


def commit_reflow(
    store: Any,
    *,
    project_id: str,
    before_project_state: dict[str, Any],
    next_semantic_state: dict[str, Any],
    transaction_id: str,
    evidence_refs: list[Any],
    reflow_instant: str,
    records: list[tuple[str, str, dict[str, Any]]] | None = None,
    evaluation_expires_at: str | None = None,
    mandatory_invariant_bindings: list[dict[str, Any]] | None = None,
    fault: Any | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build the successor State and commit it atomically. Returns ``(state, ref)``.

    *fault* is passed straight through to ``FileStateStore.commit`` -- it exists only so
    a crash-recovery test can inject a ``SimulatedCrash`` at one of the Store's own
    ``STAGES`` and prove this module's commit survives it exactly as
    ``store/file_store.py``'s own tests already prove the Store itself does. Production
    callers never pass it.

    *ref* is ``{"kind": "state_transition", "id": transaction_id}`` -- the exact reference
    a Difference lifecycle event's ``reflow_transition_ref`` and this same ``project_state``
    document's own ``lineage_head_ref`` both name, so the two agree on which single
    committed transition authorized the transition by construction, not by convention.

    Idempotent by the Store's own contract: replaying the identical *transaction_id* with
    identical canonical inputs returns the same committed State rather than erroring, and a
    different payload under the same *transaction_id* raises
    ``TransactionConflictError`` -- both are the Store's behavior, not this function's.

    *records* is F3's atomic reference-closure: every immutable record (Closure Evaluation,
    Difference lifecycle event, admitted Evidence, ...) this transition's committed
    ``state_transition`` references, staged and promoted in the same Store transaction so a
    committed State can never dangle a reference toward a record that never committed.

    *evaluation_expires_at* is F5/G18's *second* freshness check -- the evaluator's own
    deadline is re-verified against the explicit *reflow_instant* immediately before commit,
    never against a wall clock, so an Evaluation that went stale between being computed and
    being committed cannot still close the Difference it was computed for.

    *mandatory_invariant_bindings* is R2-G19's Atomic-Reflow pre-commit re-resolution: the
    same ``candidate_invariant_evaluation_bindings`` the Evaluation admitted are re-checked,
    immediately before commit, against the currently pinned v0.1 mandatory Invariant
    registry (:func:`.invariant_registry.mandatory_bindings_still_match`). ``None`` or an
    empty list is a no-op -- a candidate-free (``TERMINAL_POLICY_ONLY``) route never
    supplies any bindings to begin with.
    """

    _refuse_natural_path_evidence(store, project_id, records, evidence_refs)
    return _commit_transition(
        store,
        project_id=project_id,
        before_project_state=before_project_state,
        next_semantic_state=next_semantic_state,
        transaction_id=transaction_id,
        evidence_refs=evidence_refs,
        reflow_instant=reflow_instant,
        records=records,
        evaluation_expires_at=evaluation_expires_at,
        mandatory_invariant_bindings=mandatory_invariant_bindings,
        fault=fault,
    )


#: The Store kind every Evidence record is persisted and referenced under.
_EVIDENCE_RECORD_KIND = "observation_evidence"


def _is_natural_path_evidence(body: Any) -> bool:
    return isinstance(body, Mapping) and (
        body.get("evidence_level") == "E4" or "natural_path_provenance" in body
    )


def _evidence_reference_ids(value: Any, found: set[str]) -> None:
    if isinstance(value, Mapping):
        if value.get("kind") == _EVIDENCE_RECORD_KIND and isinstance(value.get("id"), str):
            found.add(value["id"])
        for item in value.values():
            _evidence_reference_ids(item, found)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _evidence_reference_ids(item, found)


def _natural_path_evidence_named(
    store: Any,
    project_id: str,
    records: list[tuple[str, str, dict[str, Any]]] | None,
    evidence_refs: list[Any],
) -> dict[str, Any]:
    """Every natural-path (E4) Evidence this transition would persist or reference -- in its own
    records, or already in the Store under a reference one of them (or *evidence_refs*) names."""

    batch = {
        record_id: body
        for kind, record_id, body in records or []
        if kind == _EVIDENCE_RECORD_KIND
    }
    found = {record_id: body for record_id, body in batch.items() if _is_natural_path_evidence(body)}
    named: set[str] = set()
    _evidence_reference_ids([body for _, _, body in records or []], named)
    _evidence_reference_ids(list(evidence_refs or []), named)
    for record_id in sorted(named - set(batch)):
        try:
            body = store.resolve_record(project_id, _EVIDENCE_RECORD_KIND, record_id)
        except (KeyError, OSError, TypeError, ValueError):
            body = None
        if _is_natural_path_evidence(body):
            found[record_id] = body
    return found


def _refuse_natural_path_evidence(
    store: Any,
    project_id: str,
    records: list[tuple[str, str, dict[str, Any]]] | None,
    evidence_refs: list[Any],
) -> None:
    """Issue #128 stage 2c: a transition that persists or rests on natural-path (E4) Evidence is
    committed only by the canonical Reflow, which re-derived that Evidence through the Runtime
    handoff itself. This public committer refuses it -- a Closure Evaluation obtained from the
    public evaluation, or assembled by a caller, never becomes a canonical closure here."""

    named = _natural_path_evidence_named(store, project_id, records, evidence_refs)
    if named:
        raise ReflowValidationError(
            "natural-path (E4) Evidence is committed only by the canonical Reflow, which "
            f"re-derives it through the Runtime handoff -- refused here: {sorted(named)}"
        )


def _commit_reproduced_reflow(
    store: Any,
    *,
    natural_path_reproductions: Any,
    project_id: str,
    before_project_state: dict[str, Any],
    next_semantic_state: dict[str, Any],
    transaction_id: str,
    evidence_refs: list[Any],
    reflow_instant: str,
    records: list[tuple[str, str, dict[str, Any]]] | None = None,
    evaluation_expires_at: str | None = None,
    mandatory_invariant_bindings: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The canonical Reflow's commit of a transition that rests on natural-path (E4) Evidence
    (Issue #128 stage 2c). Its one caller is ``reflow.route.reflow`` (a static contract test holds
    it), and every E4 record the transition persists or names must be exactly one that Reflow
    itself re-derived through the Runtime handoff in this cycle -- same Evidence ID, same body."""

    reproduced = {
        record["evidence_id"]: record for record in natural_path_reproductions.records()
    }
    for record_id, body in _natural_path_evidence_named(
        store, project_id, records, evidence_refs
    ).items():
        if reproduced.get(record_id) != body:
            raise ReflowValidationError(
                "natural-path (E4) Evidence this transition names was not re-derived through the "
                f"Runtime handoff in this cycle: {record_id}"
            )
    return _commit_transition(
        store,
        project_id=project_id,
        before_project_state=before_project_state,
        next_semantic_state=next_semantic_state,
        transaction_id=transaction_id,
        evidence_refs=evidence_refs,
        reflow_instant=reflow_instant,
        records=records,
        evaluation_expires_at=evaluation_expires_at,
        mandatory_invariant_bindings=mandatory_invariant_bindings,
        fault=None,
    )


def _commit_transition(
    store: Any,
    *,
    project_id: str,
    before_project_state: dict[str, Any],
    next_semantic_state: dict[str, Any],
    transaction_id: str,
    evidence_refs: list[Any],
    reflow_instant: str,
    records: list[tuple[str, str, dict[str, Any]]] | None,
    evaluation_expires_at: str | None,
    mandatory_invariant_bindings: list[dict[str, Any]] | None,
    fault: Any | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if before_project_state["project_id"] != project_id:
        raise ReflowValidationError("before_project_state belongs to a different project")
    if evaluation_expires_at is not None and instant(reflow_instant) > instant(evaluation_expires_at):
        raise StaleReflowError(
            f"reflow_instant {reflow_instant!r} is past the Closure Evaluation's own "
            f"evaluation_expires_at {evaluation_expires_at!r}"
        )
    if mandatory_invariant_bindings and not mandatory_bindings_still_match(mandatory_invariant_bindings):
        raise StaleReflowError(
            "candidate_invariant_evaluation_bindings no longer match the currently pinned "
            "v0.1 mandatory Invariant registry at Atomic-Reflow commit time (R2-G19)"
        )

    next_project_state, event = build_state_transition(
        before_project_state=before_project_state,
        next_semantic_state=next_semantic_state,
        transaction_id=transaction_id,
        evidence_refs=evidence_refs,
        reflow_instant=reflow_instant,
    )
    committed = commit_state_transition(
        store,
        project_id,
        before_project_state["state_revision"],
        before_project_state["semantic_fingerprint"],
        next_project_state,
        event,
        records=records,
        fault=fault,
    )
    return committed, {"kind": "state_transition", "id": transaction_id}
