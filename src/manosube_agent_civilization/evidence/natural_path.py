"""The natural-path predicate (Issue #128, stage 1): may a set of execution records stand as proof that a
Runtime's *registered* natural path ran?

```text
RECORD FETCHED          != NATURAL PATH RAN
ISSUER ALLOWED          != LAUNCHED BY THE REGISTERED LAUNCHER
NATURAL PATH RAN        != RESULT MET THE REQUIRED CLAIMS
NATURAL PATH RAN        != CAUSED BY THE CHANGE
```

Issue #128 (structural advisor's judgment, Human ratification) decided the predicate; this module states it
and nothing more. It is **not a deriver**: there is still exactly one, :func:`derive_evidence`, and this
module names no Evidence Level. It answers one question -- ``NATURAL_PATH_SHOWN`` or
``NATURAL_PATH_NOT_SHOWN`` with every reason -- so the second stage can let the deriver read it from
Kernel-produced records only (the bound runtime from an ACTIVE, Human-signed deployment declaration; the
records from the Kernel's own runtime observation receipts). Until that stage lands, ``DERIVABLE_LEVELS``
does not change and a policy asking for the natural-path level stays held.

What the predicate requires, every item checked and every failure named (fail-closed):

1. **Acquired by the Kernel, content as addressed.** Both records -- the launch record and the execution
   record -- were fetched by the Kernel's own observation from a source the binding allows, and the bytes
   fetched hash to the content address the record is known by. Nothing a caller pasted is read.
2. **Bound issuers, one runtime.** The execution record's issuer and the launch record's issuer are the
   ones the binding names for *this* runtime (two distinct parties: a runner cannot launch itself into
   the natural path), and both records name this runtime.
3. **The registered launcher launched this run.** The launch record names a launch path the binding
   registers, and carries the SAME run id as the execution record. An execution record with no launch
   record of its run id -- a run started by hand and then declared natural -- is not shown.
4. **Order.** Launched no later than started; started no later than ended.
5. **Effective code and configuration** stated by the execution record.
6. **A result.** ``SUCCEEDED`` or ``FAILED`` -- a failed run is still a natural-path run; whether it met
   the required claims is Difference's question, never asked here.
7. **Fresh twice, and in time.** The run ended, and each record was fetched, within the bounds the caller
   states, measured from an instant the caller admits (this module reads no clock) -- and none of them
   after it; the launch record was fetched no earlier than the launch, the execution record no earlier
   than the run's end.
8. **Identifiers are values.** Every identifier in the binding's lists and every identifier a record is
   matched by is a non-empty string; a missing id never matches a list.

Correspondence to a Change (the effective code contains it) is a separate question with its own function
(:func:`code_contains_change`); it is not part of the natural-path predicate.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

SHOWN = "NATURAL_PATH_SHOWN"
NOT_SHOWN = "NATURAL_PATH_NOT_SHOWN"
RESULTS: frozenset[str] = frozenset({"SUCCEEDED", "FAILED"})
RECORD_KINDS: tuple[str, ...] = ("launch", "execution")

#: Every reason the predicate can give, so a refusal says what would have to exist.
REASONS: dict[str, str] = {
    "BINDING_INCOMPLETE": "the binding does not name the runtime, both issuers, the launch paths and the sources",
    "ISSUERS_NOT_DISTINCT": "the binding names one party as both launcher and runner",
    "RECORD_MISSING": "a launch record and an execution record are both required",
    "NOT_ACQUIRED_BY_THE_KERNEL": "the record was not fetched by the Kernel's own observation",
    "SOURCE_NOT_ALLOWED": "the record was fetched from a source the binding does not allow",
    "CONTENT_ADDRESS_MISMATCH": "the bytes fetched do not hash to the record's content address",
    "ISSUER_NOT_BOUND": "the record's issuer is not the one the binding names for this runtime",
    "OTHER_RUNTIME": "the record names another runtime",
    "LAUNCH_PATH_NOT_REGISTERED": "the launch record names a launch path the binding does not register",
    "RUN_ID_MISMATCH": "the launch record and the execution record carry different run ids",
    "RUN_ID_MISSING": "a record carries no run id",
    "TIME_MISSING": "a launch, start or end instant is missing or unreadable",
    "ORDER_VIOLATED": "launched after started, or started after ended",
    "EFFECTIVE_CODE_MISSING": "the execution record states no effective code",
    "EFFECTIVE_CONFIG_MISSING": "the execution record states no effective configuration",
    "RESULT_MISSING": "the execution record states no result",
    "RUN_TOO_OLD": "the run ended before the freshness bound",
    "FETCH_TOO_OLD": "a record was fetched before the freshness bound",
    "AFTER_THE_ADMITTED_INSTANT": "an instant (an end or a fetch) lies after the instant admitted for the check",
    "FETCHED_BEFORE_THE_EVENT": "the launch record was fetched before the launch, or the execution record "
    "before the run ended",
    "ID_MISSING": "a record carries no source id or launch path id to match",
}


def _instant(x: Any) -> datetime | None:
    if not isinstance(x, str):
        return None
    try:
        t = datetime.fromisoformat(x.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo is not None else None


def _text(x: Any) -> bool:
    return isinstance(x, str) and bool(x.strip())


def _ids(x: Any) -> bool:
    """A non-empty list of identifiers, every one a non-empty string (``[None]`` or ``[""]`` is no list)."""
    return isinstance(x, (list, tuple)) and bool(x) and all(_text(i) for i in x)


def _member(x: Any, allowed: Any) -> bool:
    """A valid identifier found in a valid list -- a missing id never matches anything."""
    return _text(x) and _ids(allowed) and x in allowed


def check_natural_path(
    *,
    binding: Mapping[str, Any],
    records: Mapping[str, Mapping[str, Any]],
    admitted_instant: str,
    max_run_age: timedelta,
    max_fetch_age: timedelta,
) -> dict[str, Any]:
    """``{"predicate": SHOWN | NOT_SHOWN, "reasons": [...], "run_id": ..., "result": ...}``.

    *binding*: ``runtime_id``, ``execution_issuer_id``, ``launch_issuer_id``, ``launch_path_ids`` (list),
    ``allowed_source_ids`` (list).  *records*: ``{"launch": ..., "execution": ...}``, each with
    ``acquisition`` (``by_kernel``, ``source_id``, ``fetched_at``, ``content_sha256_of_bytes``),
    ``content_sha256``, ``issuer_id``, ``runtime_id``, ``run_id``; the launch record also ``launch_path_id``
    and ``launched_at``; the execution record also ``started_at``, ``ended_at``, ``effective_code_ref``,
    ``effective_config_ref``, ``result``.  *admitted_instant*: the instant freshness is measured from."""

    reasons: list[str] = []

    def no(code: str, record: str | None = None) -> None:
        tag = f"{code}:{record}" if record else code
        if tag not in reasons:
            reasons.append(tag)

    now = _instant(admitted_instant)
    if now is None:
        no("TIME_MISSING", "admitted_instant")
    bind_ok = (
        _text(binding.get("runtime_id"))
        and _text(binding.get("execution_issuer_id"))
        and _text(binding.get("launch_issuer_id"))
        and _ids(binding.get("launch_path_ids"))
        and _ids(binding.get("allowed_source_ids"))
    )
    if not bind_ok:
        no("BINDING_INCOMPLETE")
    elif binding["execution_issuer_id"] == binding["launch_issuer_id"]:
        no("ISSUERS_NOT_DISTINCT")
    issuer_of = {
        "launch": binding.get("launch_issuer_id"),
        "execution": binding.get("execution_issuer_id"),
    }

    fetched_at: dict[str, datetime | None] = {}
    for kind in RECORD_KINDS:
        r = records.get(kind)
        if not isinstance(r, Mapping):
            no("RECORD_MISSING", kind)
            continue
        acq = r.get("acquisition")
        if not isinstance(acq, Mapping) or acq.get("by_kernel") is not True:
            no("NOT_ACQUIRED_BY_THE_KERNEL", kind)
        else:
            if not _text(acq.get("source_id")):
                no("ID_MISSING", f"{kind}.source_id")
            elif not _member(acq.get("source_id"), binding.get("allowed_source_ids")):
                no("SOURCE_NOT_ALLOWED", kind)
            if not _text(r.get("content_sha256")) or acq.get("content_sha256_of_bytes") != r.get(
                "content_sha256"
            ):
                no("CONTENT_ADDRESS_MISMATCH", kind)
            fetched = fetched_at[kind] = _instant(acq.get("fetched_at"))
            if fetched is None:
                no("TIME_MISSING", f"{kind}.fetched_at")
            elif now is not None and fetched > now:
                no("AFTER_THE_ADMITTED_INSTANT", f"{kind}.fetched_at")
            elif now is not None and now - fetched > max_fetch_age:
                no("FETCH_TOO_OLD", kind)
        if r.get("issuer_id") != issuer_of[kind] or not _text(r.get("issuer_id")):
            no("ISSUER_NOT_BOUND", kind)
        if r.get("runtime_id") != binding.get("runtime_id"):
            no("OTHER_RUNTIME", kind)
        if not _text(r.get("run_id")):
            no("RUN_ID_MISSING", kind)

    launch, execution = records.get("launch"), records.get("execution")
    if isinstance(launch, Mapping) and isinstance(execution, Mapping):
        if not _text(launch.get("launch_path_id")):
            no("ID_MISSING", "launch.launch_path_id")
        elif not _member(launch.get("launch_path_id"), binding.get("launch_path_ids")):
            no("LAUNCH_PATH_NOT_REGISTERED", "launch")
        if (
            _text(launch.get("run_id"))
            and _text(execution.get("run_id"))
            and launch["run_id"] != execution["run_id"]
        ):
            no("RUN_ID_MISMATCH")
        launched, started, ended = (
            _instant(launch.get("launched_at")),
            _instant(execution.get("started_at")),
            _instant(execution.get("ended_at")),
        )
        for name, t in (("launched_at", launched), ("started_at", started), ("ended_at", ended)):
            if t is None:
                no("TIME_MISSING", name)
        if launched and started and ended and not (launched <= started <= ended):
            no("ORDER_VIOLATED")
        if ended is not None and now is not None and ended > now:
            no("AFTER_THE_ADMITTED_INSTANT", "ended_at")
        elif ended is not None and now is not None and now - ended > max_run_age:
            no("RUN_TOO_OLD")
        # a record is fetched after the event it records: the launch record no earlier than the launch, the
        # execution record no earlier than the run's end (a completion record fetched before the end is not one)
        fl, fe = fetched_at.get("launch"), fetched_at.get("execution")
        if launched is not None and fl is not None and fl < launched:
            no("FETCHED_BEFORE_THE_EVENT", "launch")
        if ended is not None and fe is not None and fe < ended:
            no("FETCHED_BEFORE_THE_EVENT", "execution")
        if not _text(execution.get("effective_code_ref")):
            no("EFFECTIVE_CODE_MISSING")
        if not _text(execution.get("effective_config_ref")):
            no("EFFECTIVE_CONFIG_MISSING")
        # a malformed result (a list, an object) is a missing result, never an exception: the predicate
        # reports it with every other reason
        res = execution.get("result")
        if not isinstance(res, str) or res not in RESULTS:
            no("RESULT_MISSING")

    return {
        "predicate": NOT_SHOWN if reasons else SHOWN,
        "reasons": reasons,
        "run_id": (execution or {}).get("run_id") if isinstance(execution, Mapping) else None,
        "result": (execution or {}).get("result") if isinstance(execution, Mapping) else None,
        "not_decided_here": [
            "evidence_level",
            "required_claims",
            "change_correspondence",
            "causality",
        ],
    }


def code_contains_change(execution: Mapping[str, Any], change_code_refs: list[str]) -> bool:
    """Whether the run's effective code is one of the code identities that contain the Change (supplied by
    the Change's own record, never by the run).  Separate from the natural-path predicate by design."""

    ref = execution.get("effective_code_ref")
    return _text(ref) and ref in set(change_code_refs)


# --------------------------------------------------------------------------------------------- #
# Stage 2 (Issue #128, ADR-0033): re-verification of a Runtime-resolved grounding.
#
# The Runtime layer Boots, resolves the committed records from the Store and establishes which
# generations are current at one judgement point. It hands this module the records themselves
# and, separately, the anchor (the Boot-restored Human key and the current ids). Nothing it
# hands over is believed: every signature, fingerprint, reference and the predicate itself is
# recomputed here. What cannot be recomputed in a pure layer -- that the key is the one Boot
# restored, and that the ids are the Store's current generations -- is the Runtime handoff's
# own responsibility, and the only route to E4 is the one call the handoff makes (the generic
# request entry refuses a natural-path grounding outright).
# --------------------------------------------------------------------------------------------- #

import hashlib as _hashlib  # noqa: E402

from manosube_agent_civilization.state.canonicalize import canonical_json_bytes  # noqa: E402

#: The fields the identity, the semantic fingerprint and the Human Authority signature of a
#: ``natural_path_declaration`` cover -- defined once, here, and imported by the Runtime committer.
NATURAL_PATH_DECLARATION_SEMANTIC_FIELDS: tuple[str, ...] = (
    "schema_version",
    "project_id",
    "project_binding_ref",
    "runtime_id",
    "launcher",
    "runner",
    "launch_path_ids",
    "key_custody",
    "freshness",
    "human_authority_ref",
    "status",
    "declared_at",
    "valid_from",
    "valid_until",
    "generation",
    "predecessor_ref",
)

#: What every signed record body must carry, so a signature can never be moved to another
#: Runtime, another launch path, another run, or another declaration generation.
RECORD_BINDING_FIELDS: dict[str, tuple[str, ...]] = {
    "launch": (
        "record_kind",
        "runtime_id",
        "launch_path_id",
        "run_id",
        "issuer_id",
        "natural_path_declaration_id",
        "natural_path_declaration_generation",
    ),
    "execution": (
        "record_kind",
        "runtime_id",
        "run_id",
        "issuer_id",
        "natural_path_declaration_id",
        "natural_path_declaration_generation",
    ),
}
ROLE_OF = {"launch": "launcher", "execution": "runner"}


def natural_path_declaration_signing_payload(declaration: Mapping[str, Any]) -> bytes:
    missing = [f for f in NATURAL_PATH_DECLARATION_SEMANTIC_FIELDS if f not in declaration]
    if missing:
        raise ValueError(
            f"natural_path_declaration carries no readable {', '.join(missing)} -- its own "
            "identity cannot be recomputed"
        )
    return canonical_json_bytes(
        {f: declaration[f] for f in NATURAL_PATH_DECLARATION_SEMANTIC_FIELDS}
    )


def record_signing_payload(observed_fields: Mapping[str, Any]) -> bytes:
    """The bytes a launcher / runner signs: the canonical JSON of the observed record minus its
    own ``signature`` -- the same canonicalization the content fingerprint is taken over."""

    return canonical_json_bytes({k: v for k, v in observed_fields.items() if k != "signature"})


#: The fields a Runtime Observation Envelope's semantic fingerprint covers -- the same tuple the
#: Runtime package mints envelopes under (``runtime.identity.ENVELOPE_SEMANTIC_FIELDS``); a contract
#: test holds the two equal, so the whole committed envelope (its ``observed_at`` above all) is
#: re-verified here, never only its body.
ENVELOPE_SEMANTIC_FIELDS: tuple[str, ...] = (
    "project_id",
    "target_identity",
    "target_fingerprint",
    "boundary",
    "boundary_fingerprint",
    "observation_request_identity",
    "observed_at",
    "observation_outcome",
    "observed_fields",
    "observed_content_fingerprint",
    "adapter_identity",
    "human_authority_ref",
)


def _same(recomputed: Any, stored: Any) -> bool:
    """Both present (non-empty strings) AND equal -- two missing values are never a match."""

    return _text(recomputed) and _text(stored) and recomputed == stored


def envelope_semantic_fingerprint(envelope: Mapping[str, Any]) -> str | None:
    """``sha256(canonical_json_bytes(projection))`` over :data:`ENVELOPE_SEMANTIC_FIELDS`, or
    ``None`` when a field is missing."""

    if any(f not in envelope for f in ENVELOPE_SEMANTIC_FIELDS):
        return None
    projection = {f: envelope[f] for f in ENVELOPE_SEMANTIC_FIELDS}
    return "sha256:" + _hashlib.sha256(canonical_json_bytes(projection)).hexdigest()


def observed_content_fingerprint(observed_fields: Mapping[str, Any]) -> str:
    """``sha256(canonical_json_bytes(observed_fields))`` -- the contract the Runtime Observation
    Envelope's ``observed_content_fingerprint`` is computed under; recomputed here, never read."""

    return "sha256:" + _hashlib.sha256(canonical_json_bytes(dict(observed_fields))).hexdigest()


def _signed_by(payload: bytes, signature: Any, key: Mapping[str, Any]) -> bool:
    from manosube_agent_civilization.binding.signature import (
        SUPPORTED_SIGNATURE_ALGORITHM,
        verify_ed25519_signature,
    )

    if not isinstance(signature, Mapping) or not isinstance(key, Mapping):
        return False
    if (
        signature.get("algorithm") != SUPPORTED_SIGNATURE_ALGORITHM
        or key.get("algorithm") != SUPPORTED_SIGNATURE_ALGORITHM
    ):
        return False
    if signature.get("key_id") != key.get("key_id"):
        return False
    value, public = signature.get("value"), key.get("public_key")
    if not isinstance(value, str) or not isinstance(public, str):
        return False
    return verify_ed25519_signature(public_key_hex=public, message=payload, signature_hex=value)


GROUNDING_REASONS: dict[str, str] = {
    "GROUNDING_INCOMPLETE": "the grounding does not carry the declaration, both deployment declarations and both envelopes",
    "ANCHOR_INCOMPLETE": "the anchor carries no Human key or no current ids",
    "DECLARATION_NOT_HUMAN_SIGNED": "the natural path declaration does not verify against the anchored Human key",
    "DECLARATION_NOT_CURRENT": "the natural path declaration is not the current generation at the judgement point",
    "DECLARATION_NOT_ACTIVE": "the natural path declaration is not ACTIVE",
    "DECLARATION_OUT_OF_WINDOW": "the admitted instant lies outside the declaration's validity window",
    "DEPLOYMENT_NOT_AS_DECLARED": "a deployment declaration is not the exact id, fingerprint and generation the declaration names",
    "DEPLOYMENT_NOT_CURRENT": "a deployment declaration is not the current generation at the judgement point",
    "ENVELOPE_NOT_OBSERVED": "an envelope's outcome is not OBSERVED",
    "ENVELOPE_FROM_ANOTHER_DEPLOYMENT": "an envelope was observed against a deployment other than its role's",
    "CONTENT_FINGERPRINT_MISMATCH": "an envelope's observed fields do not hash to its observed content fingerprint",
    "FIELDS_WITHHELD": "the observation boundary redacted or did not permit a field the record needs",
    "RECORD_NOT_BOUND": "a record body lacks a binding field or names another runtime, declaration or generation",
    "RECORD_NOT_SIGNED_BY_ITS_PARTY": "a record body is not signed by the key the declaration names for its role",
    "LAUNCH_OBSERVED_AFTER_EXECUTION": "the launch record was observed after the execution record",
    "ENVELOPE_FINGERPRINT_MISMATCH": "an envelope does not hash to its own semantic fingerprint (any field changed)",
    "OBSERVED_AT_MISSING": "the execution envelope carries no readable observed_at",
}


def verify_natural_path_grounding(
    grounding: Mapping[str, Any], anchor: Mapping[str, Any]
) -> dict[str, Any]:
    """Re-verify a Runtime-resolved grounding and run the natural-path predicate on it.

    Returns ``{"predicate", "reasons", "admitted_instant", "verified_by_kernel",
    "premised_by_human"}``; never raises on bad content (every failure is a reason). The
    admitted instant is the execution envelope's own ``observed_at`` -- the Kernel's own
    observation of the run's record -- never a Boot instant and never a clock."""

    reasons: list[str] = []

    def no(code: str, where: str | None = None) -> None:
        tag = f"{code}:{where}" if where else code
        if tag not in reasons:
            reasons.append(tag)

    npd = grounding.get("natural_path_declaration")
    deps: dict[str, Any] = {
        "launcher": grounding.get("launcher_deployment_declaration"),
        "runner": grounding.get("runner_deployment_declaration"),
    }
    envs: dict[str, Any] = {
        "launch": grounding.get("launch_envelope"),
        "execution": grounding.get("execution_envelope"),
    }
    if not isinstance(npd, Mapping) or not all(
        isinstance(x, Mapping) for x in (*deps.values(), *envs.values())
    ):
        return {
            "predicate": NOT_SHOWN,
            "reasons": ["GROUNDING_INCOMPLETE"],
            "admitted_instant": None,
            "verified_by_kernel": None,
            "premised_by_human": None,
        }
    key = anchor.get("human_authority_signing_key")
    current = anchor.get("current_ids")
    if not isinstance(key, Mapping) or not isinstance(current, Mapping):
        return {
            "predicate": NOT_SHOWN,
            "reasons": ["ANCHOR_INCOMPLETE"],
            "admitted_instant": None,
            "verified_by_kernel": None,
            "premised_by_human": None,
        }

    try:
        npd_payload = natural_path_declaration_signing_payload(npd)
    except ValueError:
        npd_payload = b""
        no("GROUNDING_INCOMPLETE", "natural_path_declaration")
    if not npd_payload or not _signed_by(npd_payload, npd.get("signature"), key):
        no("DECLARATION_NOT_HUMAN_SIGNED")
    npd_id = (
        "NATURAL-PATH-DECLARATION-" + _hashlib.sha256(npd_payload).hexdigest().upper()
        if npd_payload
        else None
    )
    if (
        npd_id is None
        or npd.get("natural_path_declaration_id") != npd_id
        or current.get("natural_path_declaration_id") != npd_id
    ):
        no("DECLARATION_NOT_CURRENT")
    if npd.get("status") != "ACTIVE":
        no("DECLARATION_NOT_ACTIVE")

    for role, dep in deps.items():
        ref = (npd.get(role) or {}).get("deployment_declaration") or {}
        if not (
            _same(dep.get("runtime_deployment_declaration_id"), ref.get("id"))
            and _same(
                dep.get("runtime_deployment_declaration_semantic_fingerprint"),
                ref.get("semantic_fingerprint"),
            )
            and isinstance(dep.get("generation"), int)
            and not isinstance(dep.get("generation"), bool)
            and dep.get("generation") == ref.get("generation")
        ):
            no("DEPLOYMENT_NOT_AS_DECLARED", role)
        if current.get(f"{role}_deployment_declaration_id") != dep.get(
            "runtime_deployment_declaration_id"
        ) or not _text(dep.get("runtime_deployment_declaration_id")):
            no("DEPLOYMENT_NOT_CURRENT", role)

    bodies: dict[str, Mapping[str, Any]] = {}
    for kind, env in envs.items():
        role = ROLE_OF[kind]
        if env.get("observation_outcome") != "OBSERVED":
            no("ENVELOPE_NOT_OBSERVED", kind)
        dep_ref = ((env.get("target_identity") or {}).get("deployment_declaration_ref") or {}).get(
            "id"
        )
        if not _same(
            dep_ref, ((npd.get(role) or {}).get("deployment_declaration") or {}).get("id")
        ):
            no("ENVELOPE_FROM_ANOTHER_DEPLOYMENT", kind)
        fields = env.get("observed_fields")
        if not isinstance(fields, Mapping):
            no("FIELDS_WITHHELD", kind)
            continue
        if not _same(observed_content_fingerprint(fields), env.get("observed_content_fingerprint")):
            no("CONTENT_FINGERPRINT_MISMATCH", kind)
        # the WHOLE committed envelope, not only its body: observed_at (the E4 instant), the target,
        # the boundary and the outcome are all covered by its own semantic fingerprint
        if not _same(
            envelope_semantic_fingerprint(env), env.get("runtime_observation_semantic_fingerprint")
        ):
            no("ENVELOPE_FINGERPRINT_MISMATCH", kind)
        boundary = env.get("boundary") or {}
        redacted = set(boundary.get("redaction_fields") or [])
        permitted = boundary.get("permitted_fields")
        needed = set(RECORD_BINDING_FIELDS[kind]) | {"signature"}
        if (
            redacted & (set(fields) | needed)
            or not needed <= set(fields)
            or not isinstance(permitted, (list, tuple))
            or not (set(fields) | needed) <= set(permitted)
        ):
            no("FIELDS_WITHHELD", kind)
        bodies[kind] = fields
        party = npd.get(role) or {}
        if (
            fields.get("record_kind") != kind
            or fields.get("runtime_id") != npd.get("runtime_id")
            or fields.get("natural_path_declaration_id") != npd.get("natural_path_declaration_id")
            or fields.get("natural_path_declaration_generation") != npd.get("generation")
            or fields.get("issuer_id") != (party.get("signing_key") or {}).get("key_id")
        ):
            no("RECORD_NOT_BOUND", kind)
        if not _signed_by(
            record_signing_payload(fields), fields.get("signature"), party.get("signing_key") or {}
        ):
            no("RECORD_NOT_SIGNED_BY_ITS_PARTY", kind)

    admitted = envs["execution"].get("observed_at")
    t_launch, t_exec = _instant(envs["launch"].get("observed_at")), _instant(admitted)
    if t_launch is not None and t_exec is not None and t_launch > t_exec:
        no("LAUNCH_OBSERVED_AFTER_EXECUTION")
    if t_exec is None:
        no("OBSERVED_AT_MISSING")
    # the same lower bound in_force_at applies: max(valid_from, declared_at)
    t_from, t_decl, t_until = (
        _instant(npd.get("valid_from")),
        _instant(npd.get("declared_at")),
        _instant(npd.get("valid_until")),
    )
    if (
        t_exec is None
        or t_from is None
        or t_decl is None
        or t_until is None
        or not (max(t_from, t_decl) <= t_exec <= t_until)
    ):
        no("DECLARATION_OUT_OF_WINDOW")

    fresh = npd.get("freshness") or {}
    if len(bodies) == 2 and isinstance(admitted, str):

        def rec(kind: str) -> dict[str, Any]:
            env, body = envs[kind], dict(bodies[kind])
            body.update(
                {
                    "acquisition": {
                        "by_kernel": True,
                        "source_id": (
                            (env.get("target_identity") or {}).get("deployment_declaration_ref")
                            or {}
                        ).get("id"),
                        "fetched_at": env.get("observed_at"),
                        "content_sha256_of_bytes": observed_content_fingerprint(bodies[kind]),
                    },
                    "content_sha256": env.get("observed_content_fingerprint"),
                }
            )
            return body

        predicate = check_natural_path(
            binding={
                "runtime_id": npd.get("runtime_id"),
                "execution_issuer_id": ((npd.get("runner") or {}).get("signing_key") or {}).get(
                    "key_id"
                ),
                "launch_issuer_id": ((npd.get("launcher") or {}).get("signing_key") or {}).get(
                    "key_id"
                ),
                "launch_path_ids": list(npd.get("launch_path_ids") or []),
                "allowed_source_ids": [
                    ((npd.get("launcher") or {}).get("deployment_declaration") or {}).get("id"),
                    ((npd.get("runner") or {}).get("deployment_declaration") or {}).get("id"),
                ],
            },
            records={"launch": rec("launch"), "execution": rec("execution")},
            admitted_instant=admitted,
            max_run_age=timedelta(seconds=int(fresh.get("max_run_age_seconds") or 0)),
            max_fetch_age=timedelta(seconds=int(fresh.get("max_fetch_age_seconds") or 0)),
        )
        for r in predicate["reasons"]:
            no(r)
        run_id, result = predicate["run_id"], predicate["result"]
    else:
        run_id, result = None, None

    return {
        "predicate": NOT_SHOWN if reasons else SHOWN,
        "reasons": reasons,
        "admitted_instant": admitted if isinstance(admitted, str) else None,
        "verified_by_kernel": {
            "natural_path_declaration": {
                "id": npd.get("natural_path_declaration_id"),
                "generation": npd.get("generation"),
            },
            "launcher_deployment_declaration": (npd.get("launcher") or {}).get(
                "deployment_declaration"
            ),
            "runner_deployment_declaration": (npd.get("runner") or {}).get(
                "deployment_declaration"
            ),
            "launch_envelope_id": envs["launch"].get("runtime_observation_envelope_id"),
            "execution_envelope_id": envs["execution"].get("runtime_observation_envelope_id"),
            "run_id": run_id,
            "result": result,
            "checks": [
                "human_signature",
                "current_generations",
                "deployment_bindings",
                "envelope_outcomes",
                "content_fingerprints",
                "record_bindings",
                "party_signatures",
                "natural_path_predicate",
            ],
        },
        "premised_by_human": dict(npd.get("key_custody") or {}),
    }
