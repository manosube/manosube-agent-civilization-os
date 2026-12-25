"""The Runtime natural-path handoff (Issue #128 stage 2b, ADR-0033 §4): the only route to E4.

The Runtime layer owns what a pure layer cannot establish -- the Human key a fresh Boot restores,
and which committed generations the Store's chains hold -- and the Evidence layer re-verifies
everything handed to it and decides the level. This module resolves, from the Store only:

```text
natural_path_declaration        by id; its own Binding Booted for the Human key
launcher / runner deployment    the exact ids, fingerprints and generations the declaration names
launch / execution envelopes    by id; each envelope's own semantic fingerprint recomputed
```

and establishes the judgement point in one of two modes:

```text
NEW         the three declarations are the chains' CURRENT generations (read twice, before and
            after resolution: a pointer that moved in between is held), AND each was in force at
            the execution envelope's own observed_at
REPRODUCE   each was in force at that observed_at (in_force_at -- Human-signed instants and the
            chain's order); currency is not asked, so a later rotation never changes a reproduction
```

then makes the same Store-resolved preparation the generic handoff makes and calls the Evidence
owner's natural-path route -- its only caller. This function's public signature takes ids only:
the Human key and the established generations are never accepted from its caller. Anything that cannot be established is a
:class:`~.errors.RuntimeRequirementError` -- held, with the reason, never a weaker level.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from manosube_agent_civilization.evidence.engine import _derive_natural_path_evidence

from .deployment_declaration import verify_runtime_deployment_declaration_signature
from .deployment_registry import (
    DEPLOYMENT_DECLARATION_RECORD_KIND,
    current_deployment_declaration_id,
)
from .engine import require_valid_deployment_declaration
from .errors import RuntimeRequirementError
from .evidence_handoff import _confirm_derived, _prepared_verification_request
from .identity import (
    runtime_deployment_declaration_id,
    runtime_deployment_declaration_semantic_fingerprint,
    runtime_deployment_target_key,
    runtime_observation_envelope_semantic_fingerprint,
)
from .natural_path_declaration import (
    EFFECTIVE,
    NATURAL_PATH_DECLARATION_RECORD_KIND,
    current_natural_path_declaration_id,
    human_authority_signing_key_of,
    in_force_at,
    natural_path_chain_key,
    natural_path_declaration_id,
    require_valid_natural_path_declaration,
)
from .types import RUNTIME_OUTCOME_TO_RECEIPT_STATUS, RuntimeObservationReceipt

NEW = "NEW"
REPRODUCE = "REPRODUCE"
MODES = (NEW, REPRODUCE)
NATURAL_PATH_REF_KEY = "natural_path_ref"
_ENVELOPE_RECORD_KIND = "runtime_observation_envelope"


def _resolve_envelope(store: Any, project_id: str, envelope_id: Any) -> dict[str, Any]:
    if not isinstance(envelope_id, str) or not envelope_id:
        raise RuntimeRequirementError(
            f"natural path names no readable envelope id: {envelope_id!r}"
        )
    envelope = store.resolve_record(project_id, _ENVELOPE_RECORD_KIND, envelope_id)
    if (
        not isinstance(envelope, Mapping)
        or envelope.get("runtime_observation_envelope_id") != envelope_id
    ):
        raise RuntimeRequirementError(f"envelope {envelope_id!r} does not resolve in this project")
    if runtime_observation_envelope_semantic_fingerprint(dict(envelope)) != envelope.get(
        "runtime_observation_semantic_fingerprint"
    ):
        raise RuntimeRequirementError(
            f"envelope {envelope_id!r} does not hash to its own semantic fingerprint"
        )
    if envelope.get("project_id") != project_id:
        raise RuntimeRequirementError(f"envelope {envelope_id!r} belongs to another project")
    return dict(envelope)


def _resolve_deployment(
    store: Any, project_id: str, ref: Mapping[str, Any], role: str
) -> dict[str, Any]:
    dep = store.resolve_record(project_id, DEPLOYMENT_DECLARATION_RECORD_KIND, ref.get("id"))
    if not isinstance(dep, Mapping):
        raise RuntimeRequirementError(
            f"the {role} deployment declaration does not resolve: {ref.get('id')!r}"
        )
    dep = require_valid_deployment_declaration(dep)
    if runtime_deployment_declaration_id(dep) != dep.get(
        "runtime_deployment_declaration_id"
    ) or runtime_deployment_declaration_semantic_fingerprint(dep) != dep.get(
        "runtime_deployment_declaration_semantic_fingerprint"
    ):
        raise RuntimeRequirementError(
            f"the {role} deployment declaration does not reproduce its own identity"
        )
    if (
        dep["runtime_deployment_declaration_id"] != ref.get("id")
        or dep["runtime_deployment_declaration_semantic_fingerprint"]
        != ref.get("semantic_fingerprint")
        or dep.get("generation") != ref.get("generation")
    ):
        raise RuntimeRequirementError(
            f"the {role} deployment declaration is not the exact generation the natural path declaration names"
        )
    _, key = human_authority_signing_key_of(store, project_id, dep)
    if not verify_runtime_deployment_declaration_signature(dep, signing_key=key):
        raise RuntimeRequirementError(
            f"the {role} deployment declaration carries no genuine Human signature"
        )
    return dep


def _pointers(
    store: Any, project_id: str, npd: Mapping[str, Any], deps: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any]:
    state = store.load_current(project_id)
    return {
        "natural_path_declaration_id": current_natural_path_declaration_id(
            state, natural_path_chain_key(npd)
        ),
        **{
            f"{role}_deployment_declaration_id": current_deployment_declaration_id(
                state, runtime_deployment_target_key(dict(dep))
            )
            for role, dep in deps.items()
        },
    }


def route_natural_path_to_evidence(
    store: Any,
    project_id: str,
    evidence_request: Mapping[str, Any],
    *,
    mode: str,
) -> dict[str, Any]:
    """Resolve the grounding *evidence_request*'s own ``natural_path_ref`` names, establish the
    judgement point in *mode*, and return the one E4 Evidence record the Evidence owner derives --
    or refuse (held) with the reason.

    *evidence_request* is a Change-free, ``verification_observation_request``-grounded Evidence
    request (as :func:`~.evidence_handoff.route_runtime_observation_to_evidence` requires), plus
    ``natural_path_ref``: ``{"natural_path_declaration_id", "launch_envelope_id",
    "execution_envelope_id"}`` -- ids only; every record is read from the Store. Its
    ``recorded_at`` must be the execution envelope's own ``observed_at``."""

    if mode not in MODES:
        raise RuntimeRequirementError(f"natural path handoff mode must be one of {MODES}: {mode!r}")
    if not isinstance(evidence_request, Mapping):
        raise RuntimeRequirementError("evidence_request must be an explicit mapping")
    ref = evidence_request.get(NATURAL_PATH_REF_KEY)
    if not isinstance(ref, Mapping):
        raise RuntimeRequirementError("evidence_request carries no natural_path_ref")
    request = {k: v for k, v in evidence_request.items() if k != NATURAL_PATH_REF_KEY}

    npd_id = ref.get("natural_path_declaration_id")
    npd = store.resolve_record(project_id, NATURAL_PATH_DECLARATION_RECORD_KIND, npd_id)
    if not isinstance(npd, Mapping):
        raise RuntimeRequirementError(f"natural path declaration {npd_id!r} does not resolve")
    npd = require_valid_natural_path_declaration(npd)
    if (
        natural_path_declaration_id(npd) != npd_id
        or npd.get("natural_path_declaration_id") != npd_id
    ):
        raise RuntimeRequirementError(
            "the natural path declaration does not reproduce its own identity"
        )
    if npd.get("project_id") != project_id:
        raise RuntimeRequirementError("the natural path declaration belongs to another project")
    _, human_key = human_authority_signing_key_of(store, project_id, npd)

    deps = {
        role: _resolve_deployment(store, project_id, npd[role]["deployment_declaration"], role)
        for role in ("launcher", "runner")
    }
    launch = _resolve_envelope(store, project_id, ref.get("launch_envelope_id"))
    execution = _resolve_envelope(store, project_id, ref.get("execution_envelope_id"))
    observed_at = execution.get("observed_at")
    if not isinstance(observed_at, str):
        raise RuntimeRequirementError("the execution envelope carries no readable observed_at")

    before = _pointers(store, project_id, npd, deps) if mode == NEW else None
    held: list[str] = []
    for kind, id_field, record in (
        (NATURAL_PATH_DECLARATION_RECORD_KIND, "natural_path_declaration_id", npd),
        (DEPLOYMENT_DECLARATION_RECORD_KIND, "runtime_deployment_declaration_id", deps["launcher"]),
        (DEPLOYMENT_DECLARATION_RECORD_KIND, "runtime_deployment_declaration_id", deps["runner"]),
    ):
        verdict, why = in_force_at(store, project_id, kind, id_field, record, observed_at)
        if verdict != EFFECTIVE:
            held.append(f"{record.get(id_field)}:{verdict}:{why}")
    if held:
        raise RuntimeRequirementError(
            "a declaration was not established as in force at the execution record's observed_at "
            f"({observed_at}) -- held: {held}"
        )
    in_force_ids = {
        "natural_path_declaration_id": npd_id,
        "launcher_deployment_declaration_id": deps["launcher"]["runtime_deployment_declaration_id"],
        "runner_deployment_declaration_id": deps["runner"]["runtime_deployment_declaration_id"],
    }
    if mode == NEW:
        after = _pointers(store, project_id, npd, deps)
        if before != after:
            raise RuntimeRequirementError(
                "a chain pointer moved while the natural path was being resolved -- the judgement point "
                "is not consistent; held"
            )
        if after != in_force_ids:
            raise RuntimeRequirementError(
                f"a declaration is not its chain's current generation at the judgement point: {after} != {in_force_ids}"
            )

    receipt = RuntimeObservationReceipt(
        status=RUNTIME_OUTCOME_TO_RECEIPT_STATUS[execution["observation_outcome"]],
        runtime_observation_envelope_id=execution["runtime_observation_envelope_id"],
        project_id=project_id,
        target_identity=execution["target_identity"],
        boundary=execution["boundary"],
        adapter_identity=execution["adapter_identity"],
        human_authority_ref=execution["human_authority_ref"],
        input_refs=(dict(execution["target_identity"]["project_binding_ref"]),),
        observations={
            "observation_outcome": execution["observation_outcome"],
            "observed_content_fingerprint": execution["observed_content_fingerprint"],
            "observed_at": observed_at,
        },
    )
    grounding = {
        "natural_path_declaration": npd,
        "launcher_deployment_declaration": deps["launcher"],
        "runner_deployment_declaration": deps["runner"],
        "launch_envelope": launch,
        "execution_envelope": execution,
    }
    anchor = {"human_authority_signing_key": human_key, "current_ids": in_force_ids, "mode": mode}
    # the same Store-resolved preparation the generic handoff makes, then the Evidence owner's
    # natural-path route -- its one caller, with a grounding and an anchor this function itself
    # established from the Store and a fresh Boot (never taken from its own caller)
    prepared, provenance = _prepared_verification_request(store, receipt, project_id, request)
    evidence = _derive_natural_path_evidence(prepared, grounding, anchor)
    _confirm_derived(evidence, provenance, project_id)
    return evidence


__all__ = ["MODES", "NATURAL_PATH_REF_KEY", "NEW", "REPRODUCE", "route_natural_path_to_evidence"]
