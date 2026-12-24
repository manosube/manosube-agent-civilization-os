"""The Natural Path Declaration -- the Human-signed record of which launcher and which runner
carry a Runtime's registered natural path (Issue #128 stage 2, ADR-0033).

A ``runtime_deployment_declaration`` admits one deployment. A ``natural_path_declaration``
admits a *pair* of them in two roles -- the launcher, whose launch records show that a
registered launch path started a run, and the runner, whose execution records show what that
run did -- for one Runtime and its registered launch paths. Each role is bound to the **exact
generation** of its own deployment declaration (id, semantic fingerprint and generation) and
carries the signing key the Kernel verifies that role's records with. The key custody the
Kernel cannot verify -- that the launcher key signs only launch records of the registered
launch path, never one a person asks it to sign -- is stated by the Human in ``key_custody``
and carried into every Evidence derived through it as a premise, apart from what the Kernel
verified.

The record is immutable and content-addressed; which one is *current* for a Runtime is the
shared monotonic chain's pointer (:mod:`.transition_chain`), moved only through
:func:`commit_natural_path_declaration`: genesis, a signed successor naming the exact current
one, or a REVOKED successor (terminal). An older generation stays individually resolvable and
signature-valid forever -- and is never current again, so it never grounds a new derivation.

The committer freshly Boots and verifies the Human Authority signature against the key that
Boot restored, exactly as :mod:`.deployment_registry` does for its own chain; it holds no key,
signs nothing and reads no clock.
"""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
from typing import Any

from manosube_agent_civilization.boot import boot_project
from manosube_agent_civilization.evidence import natural_path as _NP
from manosube_agent_civilization.state.canonicalize import canonical_json_bytes

# The Ed25519 primitive and the canonical record validator are reached through this package's own
# modules that already own those imports (deployment_declaration, engine), so the static import
# boundary of this package keeps exactly one importer of each.
from .deployment_declaration import (  # type: ignore[attr-defined]
    SUPPORTED_SIGNATURE_ALGORITHM,
    verify_ed25519_signature,
)
from .engine import parse_utc_instant, validate_runtime_record
from .errors import RuntimeRequirementError
from .transition_chain import (
    MonotonicChainSpec,
    commit_chain_transition,
    current_chain_record_id,
)

NATURAL_PATH_DECLARATION_RECORD_KIND = "natural_path_declaration"
NATURAL_PATH_DECLARATION_SCHEMA_NAME = "natural_path_declaration.schema.json"
NATURAL_PATH_CHAIN_KEY_PREFIX = "NATURAL-PATH-"

#: The semantic fields and the signing payload are defined ONCE, in the pure Evidence module that
#: re-verifies the Human signature at derivation time -- this committer and that re-verification can
#: never sign and check two different notions of what the declaration said.
NATURAL_PATH_DECLARATION_SEMANTIC_FIELDS = _NP.NATURAL_PATH_DECLARATION_SEMANTIC_FIELDS


def natural_path_declaration_signing_payload(declaration: Mapping[str, Any]) -> bytes:
    try:
        return _NP.natural_path_declaration_signing_payload(declaration)
    except ValueError as error:
        raise RuntimeRequirementError(str(error)) from error


def natural_path_declaration_id(declaration: Mapping[str, Any]) -> str:
    digest = hashlib.sha256(natural_path_declaration_signing_payload(declaration))
    return "NATURAL-PATH-DECLARATION-" + digest.hexdigest().upper()


def natural_path_declaration_semantic_fingerprint(declaration: Mapping[str, Any]) -> str:
    digest = hashlib.sha256(natural_path_declaration_signing_payload(declaration))
    return "sha256:" + digest.hexdigest()


def natural_path_chain_key(declaration: Mapping[str, Any]) -> str:
    """One chain per (project, runtime): which declaration is current for that Runtime."""

    for field in ("project_id", "runtime_id"):
        if not isinstance(declaration.get(field), str) or not declaration.get(field):
            raise RuntimeRequirementError(
                f"a natural path chain key cannot be derived without a readable {field}"
            )
    digest = hashlib.sha256(
        canonical_json_bytes(
            {"project_id": declaration["project_id"], "runtime_id": declaration["runtime_id"]}
        )
    )
    return NATURAL_PATH_CHAIN_KEY_PREFIX + digest.hexdigest().upper()


def require_valid_natural_path_declaration(declaration: Any) -> dict[str, Any]:
    """*declaration* as a plain ``dict``, proved schema-valid -- never trusted on shape alone."""

    if not isinstance(declaration, Mapping):
        raise RuntimeRequirementError(
            f"natural_path_declaration must be an explicit mapping: {declaration!r}"
        )
    body = dict(declaration)
    validate_runtime_record(
        body, NATURAL_PATH_DECLARATION_SCHEMA_NAME, context="natural_path_declaration"
    )
    if (
        body["launcher"]["deployment_declaration"]["id"]
        == body["runner"]["deployment_declaration"]["id"]
    ):
        raise RuntimeRequirementError(
            "natural_path_declaration names one deployment as both launcher and runner -- a "
            "runner cannot launch itself into the natural path"
        )
    if body["launcher"]["signing_key"]["key_id"] == body["runner"]["signing_key"]["key_id"] or (
        body["launcher"]["signing_key"]["public_key"] == body["runner"]["signing_key"]["public_key"]
    ):
        raise RuntimeRequirementError(
            "natural_path_declaration names one key for both launcher and runner"
        )
    return body


def verify_natural_path_declaration_signature(
    declaration: Mapping[str, Any], *, signing_key: Mapping[str, Any]
) -> bool:
    """Whether *declaration*'s own signature is the Human Authority's, over its own signing
    payload, by *signing_key* (always the key the calling route's own fresh Boot restored).
    ``False`` on any mismatch, never an exception."""

    signature = declaration.get("signature")
    if not isinstance(signature, Mapping):
        return False
    algorithm = signature.get("algorithm")
    if algorithm != SUPPORTED_SIGNATURE_ALGORITHM or signing_key.get("algorithm") != algorithm:
        return False
    if signature.get("key_id") != signing_key.get("key_id"):
        return False
    value, public_key = signature.get("value"), signing_key.get("public_key")
    if not isinstance(value, str) or not isinstance(public_key, str):
        return False
    try:
        message = natural_path_declaration_signing_payload(declaration)
    except RuntimeRequirementError:
        return False
    return verify_ed25519_signature(public_key_hex=public_key, message=message, signature_hex=value)


NATURAL_PATH_DECLARATION_CHAIN = MonotonicChainSpec(
    record_kind=NATURAL_PATH_DECLARATION_RECORD_KIND,
    id_field="natural_path_declaration_id",
    semantic_fingerprint_field="natural_path_declaration_semantic_fingerprint",
    require_valid=require_valid_natural_path_declaration,
    recompute_id=natural_path_declaration_id,
    recompute_semantic_fingerprint=natural_path_declaration_semantic_fingerprint,
    chain_key_of=natural_path_chain_key,
)


def current_natural_path_declaration_id(
    current_state: Mapping[str, Any], chain_key: str
) -> str | None:
    return current_chain_record_id(current_state, chain_key)


def human_authority_signing_key_of(
    store: Any, project_id: str, declaration: Mapping[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Freshly Boot *project_id* through *declaration*'s own Project Binding and return
    ``(human_authority_ref, human_authority_signing_key)`` as that Boot restored them."""

    binding_ref = declaration.get("project_binding_ref")
    binding_id = binding_ref.get("id") if isinstance(binding_ref, Mapping) else None
    if not isinstance(binding_id, str) or not binding_id:
        raise RuntimeRequirementError(
            f"natural_path_declaration carries no readable project_binding_ref.id: {binding_ref!r}"
        )
    boot_context = boot_project(store, project_id=project_id, project_binding_id=binding_id)
    signing_key = boot_context.project_binding.get("human_authority_signing_key")
    if not isinstance(signing_key, Mapping):
        raise RuntimeRequirementError(
            "the Boot-restored project_binding carries no readable human_authority_signing_key"
        )
    return dict(boot_context.human_authority_ref), dict(signing_key)


def require_human_signed(store: Any, project_id: str, declaration: Mapping[str, Any]) -> None:
    """The four commit-time requirements, the same as a deployment declaration's: a Binding that
    Boots, the Human Authority that Boot restores, a genuine signature by its key, and a validity
    window ordered as real UTC instants (no clock is read)."""

    authority_ref, signing_key = human_authority_signing_key_of(store, project_id, declaration)
    if declaration.get("human_authority_ref") != authority_ref:
        raise RuntimeRequirementError(
            "natural_path_declaration own human_authority_ref does not name the Human Authority "
            f"this call's own Boot restored: {declaration.get('human_authority_ref')!r}"
        )
    if not verify_natural_path_declaration_signature(declaration, signing_key=signing_key):
        raise RuntimeRequirementError(
            "natural_path_declaration carries no genuine Human Authority signature over its own "
            "adopted semantic fields, verified against the Boot-restored key"
        )
    if not parse_utc_instant(
        str(declaration.get("valid_from")), "natural_path_declaration.valid_from"
    ) <= (
        parse_utc_instant(
            str(declaration.get("valid_until")), "natural_path_declaration.valid_until"
        )
    ):
        raise RuntimeRequirementError("natural_path_declaration own validity window is not ordered")


def commit_natural_path_declaration(
    store: Any, project_id: str, declaration: Mapping[str, Any], *, committed_at: str
) -> dict[str, Any]:
    """Commit *declaration* and make it current for its Runtime, through the shared monotonic
    chain -- if, and only if, it is Human-signed (verified against a fresh Boot) and a legal
    transition. Returns ``{"natural_path_declaration_ref", "chain_key", "generation",
    "transition", "committed_state"}``."""

    def verify(checked: dict[str, Any], _current_state: Mapping[str, Any]) -> None:
        require_human_signed(store, project_id, checked)

    result = commit_chain_transition(
        store,
        project_id,
        declaration,
        spec=NATURAL_PATH_DECLARATION_CHAIN,
        committed_at=committed_at,
        verify=verify,
    )
    return {
        "natural_path_declaration_ref": result["record_ref"],
        "chain_key": result["chain_key"],
        "generation": result["generation"],
        "transition": result["transition"],
        "committed_state": result["committed_state"],
    }


__all__ = [
    "NATURAL_PATH_DECLARATION_CHAIN",
    "NATURAL_PATH_DECLARATION_RECORD_KIND",
    "NATURAL_PATH_DECLARATION_SEMANTIC_FIELDS",
    "commit_natural_path_declaration",
    "current_natural_path_declaration_id",
    "natural_path_chain_key",
    "natural_path_declaration_id",
    "natural_path_declaration_semantic_fingerprint",
    "natural_path_declaration_signing_payload",
    "require_human_signed",
    "require_valid_natural_path_declaration",
    "verify_natural_path_declaration_signature",
]


# --------------------------------------------------------------------------------------------- #
# Which generation was in force at an instant (Issue #128 stage 2a; structural judgment of the
# history criterion). Only Human-signed instants decide it -- ``declared_at``, ``valid_from`` and
# ``valid_until`` -- with the order the monotonic chain itself fixes (a successor always names, and
# is signed over, its exact predecessor). The Store's ``committed_at`` is caller-supplied and is
# never read for this question.
# --------------------------------------------------------------------------------------------- #

EFFECTIVE = "EFFECTIVE"
NOT_EFFECTIVE = "NOT_EFFECTIVE"
UNDETERMINED = "UNDETERMINED"


def effective_at(
    record: Mapping[str, Any], successor: Mapping[str, Any] | None, instant: str, *, context: str
) -> tuple[str, str]:
    """``(EFFECTIVE | NOT_EFFECTIVE | UNDETERMINED, reason)`` for *record* at *instant*, given its
    committed *successor* in the chain (``None`` when it has none).

    In force at ``t`` when ``max(valid_from, declared_at) <= t <= valid_until`` and either there is
    no successor or ``t < successor.declared_at`` (a REVOKED successor ends it the same way). An
    instant exactly on the successor's ``declared_at``, a successor declared before its own
    predecessor, or any unreadable instant cannot be decided: UNDETERMINED (held, never guessed).
    ``record`` must be ACTIVE to be in force at all."""

    try:
        t = parse_utc_instant(instant, f"{context}.instant")
        declared = parse_utc_instant(str(record.get("declared_at")), f"{context}.declared_at")
        start = max(
            declared, parse_utc_instant(str(record.get("valid_from")), f"{context}.valid_from")
        )
        end = parse_utc_instant(str(record.get("valid_until")), f"{context}.valid_until")
    except RuntimeRequirementError as error:
        return UNDETERMINED, f"UNREADABLE_INSTANT: {error}"
    if record.get("status") != "ACTIVE":
        return NOT_EFFECTIVE, "NOT_ACTIVE"
    if not start <= t <= end:
        return NOT_EFFECTIVE, "OUTSIDE_ITS_OWN_WINDOW"
    if successor is None:
        return EFFECTIVE, "NO_SUCCESSOR"
    try:
        succeeded = parse_utc_instant(
            str(successor.get("declared_at")), f"{context}.successor.declared_at"
        )
    except RuntimeRequirementError as error:
        return UNDETERMINED, f"UNREADABLE_SUCCESSOR_INSTANT: {error}"
    if succeeded < declared:
        return UNDETERMINED, "SUCCESSOR_DECLARED_BEFORE_ITS_PREDECESSOR"
    if t == succeeded:
        return UNDETERMINED, "INSTANT_ON_THE_SUCCESSION_BOUNDARY"
    return (EFFECTIVE, "BEFORE_ITS_SUCCESSOR") if t < succeeded else (NOT_EFFECTIVE, "SUCCEEDED")


def committed_successor(
    store: Any, project_id: str, record_kind: str, id_field: str, record: Mapping[str, Any]
) -> tuple[str, Mapping[str, Any] | None]:
    """``(FOUND | NONE | UNDETERMINED, successor)``: the one committed record of *record_kind*
    whose signed ``predecessor_ref`` names *record*. Two such records (a fork the chain's CAS should
    have prevented) or an unreadable record is UNDETERMINED, never a guess."""

    own_id = record.get(id_field)
    found: list[Mapping[str, Any]] = []
    for rid in store.list_committed_record_ids(project_id, record_kind):
        other = store.resolve_record(project_id, record_kind, rid)
        if not isinstance(other, Mapping):
            return UNDETERMINED, None
        pred = other.get("predecessor_ref")
        if isinstance(pred, Mapping) and pred.get("id") == own_id:
            found.append(other)
    if len(found) > 1:
        return UNDETERMINED, None
    return ("FOUND", found[0]) if found else ("NONE", None)


def in_force_at(
    store: Any,
    project_id: str,
    record_kind: str,
    id_field: str,
    record: Mapping[str, Any],
    instant: str,
) -> tuple[str, str]:
    """Whether the committed *record* of a monotonic chain was in force at *instant*.

    The candidate itself is first resolved from the Store by its own id and must be exactly the
    committed record (a signed but never committed declaration proves no history): otherwise
    UNDETERMINED."""

    own_id = record.get(id_field)
    committed = (
        store.resolve_record(project_id, record_kind, own_id) if isinstance(own_id, str) else None
    )
    if not isinstance(committed, Mapping) or dict(committed) != dict(record):
        return UNDETERMINED, "CANDIDATE_NOT_COMMITTED"
    state, successor = committed_successor(store, project_id, record_kind, id_field, record)
    if state == UNDETERMINED:
        return UNDETERMINED, "SUCCESSOR_HISTORY_UNDETERMINED"
    return effective_at(record, successor, instant, context=record_kind)
