"""The one Evidence deriver: what does the record of this observation actually say?

```text
RAW EVIDENCE REQUEST
→ REQUEST ADMISSION
→ PREDECESSOR REPRODUCTION BY THE CANONICAL OWNERS
→ POSITION DERIVED FROM WHAT WAS REPRODUCED
→ LEVEL DERIVED FROM STRUCTURE
→ CANONICAL EVIDENCE
```

Evidence **records** what was observed. It does not observe, and it does not decide whether
what it records is enough -- that is :mod:`.sufficiency`, against a policy Difference owns.
This module reads no clock, no filesystem, no network, no environment and no agent state.
The recording instant is a required input, because a record whose timestamp came from the
machine that wrote it is a record no reviewer can reproduce.

Three ratified semantics shape everything below (ADR-0029).

**Q1-A + Q1-ii.** Every minimum field of 第28条 is present on every Evidence record. Fields
that do not apply to a position are ``null``, not absent, so "this Evidence carries no
Change" and "this Evidence forgot to say" are different records. State is bound as
``revision + semantic_fingerprint`` and never embedded: a copy of a canonical State inside
an Evidence record is a second State that can disagree with the first.

**Q2-A.** Levels are derived from structure. E4, E5 and E6 stay in the vocabulary and are
refused here, because the Kernel names them and defines no predicate that decides them.

**Q3-A.** Change Result Evidence exists only when there is a post-change Observation to
ground it. Nothing else is renamed into it.

What is deliberately absent from the request is any way to *supply* a predecessor record.
``observation_identity``, ``change_id`` and ``decision_id`` are public pure functions, so a
supplied record can always be re-hashed into perfect internal agreement -- the Phase 5 P1
defect exactly. The request carries the predecessors' **requests**, and this module runs
:func:`observe` and :func:`derive_change` to obtain the records themselves. A forged
predecessor is therefore not refused; it is inexpressible.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from copy import deepcopy
import hashlib
from typing import Any

from manosube_agent_civilization.authority.errors import AuthorityError
from manosube_agent_civilization.change import derive_change
from manosube_agent_civilization.change.errors import ChangeError
from manosube_agent_civilization.difference import derive_differences
from manosube_agent_civilization.difference.admissibility import require_object
from manosube_agent_civilization.difference.errors import DifferenceError
from manosube_agent_civilization.difference.validation import (
    SCHEMA_BASE as CANONICAL_SCHEMA_BASE,
    validate_record as _validate_canonical_record,
)
from manosube_agent_civilization.observation import observe
from manosube_agent_civilization.observation.boundary import instant
from manosube_agent_civilization.observation.errors import ObservationError
from manosube_agent_civilization.state.canonicalize import canonical_json_bytes
from manosube_agent_civilization.state.errors import CanonicalizationError

from .errors import (
    EvidenceError,
    EvidenceValidationError,
    NaturalPathReproductionHeld,
    UngroundedChangeResultEvidenceError,
)
from .identity import evidence_id, evidence_semantic_fingerprint
from .levels import derive_level

EVIDENCE_SCHEMA_BASE = CANONICAL_SCHEMA_BASE + "evidence/"
SCHEMA_VERSION = "0.1"

#: The three positions of 第27条 (R6-F1b adds the third). They are derived, never declared:
#: a request that carries a Change request is Change Result Evidence, a request that carries
#: a ``verification_observation_request`` instead is Change-Free Verification Evidence, and
#: a request that carries neither is Observation Evidence -- a caller cannot label a record
#: one thing and populate it as another.
OBSERVATION_EVIDENCE = "OBSERVATION_EVIDENCE"
CHANGE_RESULT_EVIDENCE = "CHANGE_RESULT_EVIDENCE"
#: CLOSURE_POLICY.md §6's ``CHANGE_FREE`` row: "independent after-state Observation Evidence
#: proves the Target directly" -- no Change or Authority decision exists in this mode, so
#: this position is structurally Observation Evidence with one addition: ``after_state`` is
#: populated from a second, independent Observation, the same way Change Result Evidence's
#: own ``after_state`` is grounded in its post-change re-observation. Reflow is never this
#: position's producer (R6-F1b): a ``change_free_verification_evidence_refs`` entry that
#: Reflow's own closure request carries must resolve to a real record this engine minted,
#: never one Reflow assembled itself.
CHANGE_FREE_VERIFICATION_EVIDENCE = "CHANGE_FREE_VERIFICATION_EVIDENCE"

#: The one kind under which an Evidence record is referenced anywhere in this Kernel.
#:
#: It is the Difference reference graph's vocabulary, not a new one:
#: ``graph.REFERENCE_EDGES`` admits ``observation_evidence`` (and ``negative_evidence``,
#: which the Observation layer owns) in every slot an Evidence record can occupy, including
#: ``closure_evaluation.change_result_evidence_refs`` -- so the Difference layer already
#: refers to *both* 第27条 positions by this kind. ``observation/engine.py`` requires the
#: same kind on an Observation's ``observation_evidence_refs``.
#:
#: A record minted under any other tag is a record the canonical consumers cannot accept.
#: ``observation_evidence`` is in ``graph.EXTERNAL_KINDS``, which is what lets an Evidence
#: record live in ``01_SCHEMA/evidence/`` -- outside the Difference bundle -- and still close
#: a reference.
#:
#: This is a reference tag, not a position. 第27条's two positions stay on the record, in
#: ``evidence_position``; unifying the tag does not merge them, and the identity space stays
#: ``EVIDENCE-<digest>`` so every reference still resolves to the record it names.
EVIDENCE_REFERENCE_KIND = "observation_evidence"

#: Every key an Evidence request may carry. Closed, for the reason ``AUTHORITY_CONTRACT.md``
#: §4 gives: an ignored key is still a channel.
#:
#: Note what is *not* here. There is no ``evidence_level``, no ``status``, no
#: ``evidence_position``, no ``observation_method_class``, no ``difference_ref``, no
#: ``observation`` and no ``change``. Each of those is a conclusion, and a conclusion
#: supplied by the caller is a conclusion this engine did not reach.
#:
#: ``difference_request`` is the one that closes exact binding. Without it an Evidence record
#: named no Difference at all, and sufficiency would pair any Evidence with any Closure
#: Policy: Evidence about Difference A could carry Difference B to SUFFICIENT. The Difference
#: is now *derived*, by its own owner, from the Observation this record is about.
REQUIRED_REQUEST_KEYS: frozenset[str] = frozenset(
    {
        "schema_version",
        "recorded_at",
        "observation_request",
        "difference_request",
        "change_request",
        "post_change_observation_request",
        "verification_observation_request",
        "verification_result_provenance",
        "artifact_references",
        "predecessor_evidence_refs",
        "remaining_difference_refs",
    }
)


def _validate(record: dict[str, Any], schema_name: str, base: str, context: str) -> None:
    """Validate against the canonical schema, in Evidence's error vocabulary."""

    try:
        _validate_canonical_record(record, schema_name, base=base)
    except ValueError as error:
        raise EvidenceValidationError(f"{context}: {error}") from error


def _require_request_shape(request: Any) -> dict[str, Any]:
    """Return the request once its key set is exactly the declared one."""

    shaped = require_object(request, "evidence request")
    unknown = set(shaped) - REQUIRED_REQUEST_KEYS
    if unknown:
        raise EvidenceError(f"evidence request carries unknown keys: {sorted(unknown)}")
    missing = REQUIRED_REQUEST_KEYS - set(shaped)
    if missing:
        raise EvidenceError(f"evidence request omits required keys: {sorted(missing)}")
    if shaped["schema_version"] != SCHEMA_VERSION:
        raise EvidenceError(
            f"evidence request declares an unsupported schema_version: {shaped['schema_version']!r}"
        )
    return shaped


def _delegate(owner: Any, request: Any, context: str) -> Any:
    """Call a predecessor owner, and let no unreadable-input crash cross this boundary.

    ``observe`` reads its request keys directly: it has no declared envelope grammar, so an
    absent key surfaces as ``KeyError`` and an unhashable one as ``TypeError`` rather than
    as that owner's refusal. Those are real refusals wearing the wrong type, and a caller of
    *Evidence* must not have to catch them to learn its own request was malformed.

    The translation is deliberately at the call site and nowhere wider. Wrapping the whole
    derivation would swallow a genuine defect in this module's own code, which is the thing
    a broad ``except TypeError`` always eventually does.

    The predecessor-side gap is reported, not taken: declaring an admissibility grammar for
    the Observation request belongs to the phase that owns that request, exactly as
    ``difference/admissibility.py`` was written by the phase that owned its envelope.
    """

    try:
        return owner(require_object(request, context))
    except (KeyError, TypeError, IndexError) as error:
        raise EvidenceError(f"{context} could not be read: {error!r}") from error


def _observed(request: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run the canonical Observation Engine and return its bundle and the record it minted.

    The extraction is inside the function ``_delegate`` guards on purpose. There is no input
    for which ``observe`` returns an empty bundle, so a branch raising "no Observation was
    produced" would be a branch nothing could reach -- protection in appearance only. If that
    postcondition ever changes, the ``IndexError`` becomes an ``EvidenceError`` here rather
    than escaping as a crash, which is the outcome the unreachable branch was reaching for.
    """

    bundle: dict[str, Any] = observe(request)
    return bundle, bundle["observations"][-1]


def _minted_observation(request: Any, context: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Reproduce one Observation through its canonical owner and return what it produced.

    ``observe`` appends the Observation it mints to any prior bundle it was given, so the
    record this Evidence is about is the last one. Taking it by position rather than by a
    caller-supplied identity is what keeps the reproduction meaningful: there is no
    parameter here through which a caller could point at a record ``observe`` did not make.

    The whole bundle comes back because the Difference derivation consumes it. Deriving the
    Difference from anything else -- a second bundle, a supplied one -- would let the record
    name a Difference that was never about this observation.
    """

    bundle, minted = _delegate(_observed, request, context)
    return deepcopy(bundle), deepcopy(minted)


def _derived_difference(request: Any, bundle: dict[str, Any]) -> dict[str, Any]:
    """Derive the Difference this Evidence is about, from this Evidence's own Observation.

    The reproduced bundle is **substituted into** the derivation request before the canonical
    producer runs. Checking that a supplied bundle matched would have been weaker in a way
    that matters: it leaves a request shape in which the two can disagree, and every such
    shape eventually has a caller who makes them.

    Exactly one binding and exactly one Difference are admitted. Not a simplification --
    an Evidence record binds one Difference, so a derivation yielding two would leave the
    engine choosing which one this record is about, and a choice like that has no canonical
    owner.

    """

    shaped = require_object(deepcopy(request), "difference_request")
    bindings = shaped.get("bindings")
    if not isinstance(bindings, list) or len(bindings) != 1:
        raise EvidenceError(
            "difference_request must carry exactly one binding: an Evidence record is about "
            f"one Difference (got {len(bindings) if isinstance(bindings, list) else 'none'})"
        )
    binding = require_object(bindings[0], "difference_request binding")
    binding["observation_bundle"] = deepcopy(bundle)

    derived = _delegate(derive_differences, shaped, "difference_request")
    differences = derived.get("differences") or []
    if len(differences) != 1:
        raise EvidenceError(
            "difference_request produced "
            f"{len(differences)} Differences; an Evidence record binds exactly one"
        )
    return deepcopy(differences[0])


def _typed_references(value: Any, kind: str, context: str) -> list[dict[str, Any]]:
    """Return a deterministic, de-duplicated set of references of exactly one kind."""

    if not isinstance(value, list):
        raise EvidenceError(f"{context} must be a list of references")
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    for member in value:
        reference = require_object(member, f"{context} member")
        unknown = set(reference) - {"kind", "id", "digest"}
        if unknown:
            raise EvidenceError(f"{context} member carries unknown keys: {sorted(unknown)}")
        if reference.get("kind") != kind:
            raise EvidenceError(
                f"{context} member is not a {kind} reference: {reference.get('kind')!r}"
            )
        identity = reference.get("id")
        if not isinstance(identity, str) or not identity:
            raise EvidenceError(f"{context} member carries no readable identity")
        key = (kind, identity)
        existing = seen.get(key)
        if existing is not None and existing != reference:
            raise EvidenceError(f"{context} carries two different references for {identity}")
        seen[key] = deepcopy(reference)
    return [seen[key] for key in sorted(seen)]


def _artifact_references(value: Any) -> list[dict[str, Any]]:
    """Return the artifact set, bound by content digest and by nothing mutable.

    An artifact reference binds *integrity*: a content digest, a byte length and a media
    type. It carries no URL, no credential and no host. That is not a convenience -- a
    reference that resolved through a mutable external locator would make whatever is at
    that locator today the authority for what this Evidence says, which is the opposite of
    an immutable record (``E-003``). Where a location matters, an immutable
    ``source_snapshot`` reference the Observation layer already owns may be attached; the
    schema admits that key and no other.
    """

    if not isinstance(value, list):
        raise EvidenceError("artifact_references must be a list")
    seen: dict[str, dict[str, Any]] = {}
    for member in value:
        artifact = require_object(member, "artifact reference")
        identity = artifact.get("id")
        if not isinstance(identity, str) or not identity:
            raise EvidenceError("artifact reference carries no readable identity")
        existing = seen.get(identity)
        if existing is not None and existing != artifact:
            raise EvidenceError(
                f"artifact_references carries two different artifacts for {identity}"
            )
        seen[identity] = deepcopy(artifact)
    return [seen[key] for key in sorted(seen)]


def _state_binding(observation: dict[str, Any]) -> dict[str, Any]:
    """Return an Observation's State binding: revision and fingerprint, never a body."""

    return {
        "state_revision": observation["state_revision_observed"],
        "semantic_fingerprint": deepcopy(observation["state_fingerprint_observed"]),
    }


def _observed_result(observation: dict[str, Any]) -> dict[str, Any]:
    """Return what was observed, copied from the Observation record and judged nowhere.

    Every value here is the Observation owner's own. ``status`` in particular is carried
    through unchanged across all nine of its values, so EMPTY, UNKNOWN, UNOBSERVED, BLOCKED,
    FAILED, INCOMPLETE, INVALID and CONFLICTED each stay themselves. Collapsing any pair of
    them into "no result" is the substitution ``CLOSURE_POLICY.md`` §6 forbids, and the
    place it would happen is here.
    """

    return {
        "observation_ref": {"kind": "observation", "id": observation["observation_id"]},
        "observation_status": observation["status"],
        "blind_spot_status": observation["blind_spots"]["status"],
        "normalized_fact_refs": {
            "collection_kind": "UNORDERED_SET",
            "members": sorted(
                deepcopy(observation["normalized_fact_refs"]),
                key=lambda reference: (reference["kind"], reference["id"]),
            ),
        },
        "attempt_outcomes": {
            "collection_kind": "ORDERED_LIST",
            "members": [attempt["result"] for attempt in observation["attempts"]],
        },
    }


NATURAL_PATH_GROUNDING_KEY = "natural_path_grounding"
#: The ids-only reference a stored natural-path Evidence request carries (Issue #128 stage 2b): the
#: Runtime handoff resolves every record it names from the Store. Defined here, once; the handoff
#: imports it.
NATURAL_PATH_REF_KEY = "natural_path_ref"


def _derive_natural_path_evidence(
    request: dict[str, Any], grounding: Any, anchor: Any
) -> dict[str, Any]:
    """Issue #128 stage 2b (ADR-0033 §4): the one route to E4.

    Not part of the public API (:func:`derive_evidence` takes no anchor, and refuses a request that
    carries a grounding). Its one caller is ``runtime.natural_path_handoff``, whose own public entry
    accepts ids only and establishes the anchor itself from the Store and a fresh Boot -- a static
    contract test holds that call site to exactly one. The grounding is re-verified here in full
    (:func:`~.natural_path.verify_natural_path_grounding`); the level is decided here and nowhere
    else. The Evidence is Change-Free Verification Evidence of the execution envelope, its
    timestamp fixed to that envelope's own ``observed_at``: re-deriving it later never makes it
    newer."""

    from .natural_path import SHOWN, verify_natural_path_grounding

    if not isinstance(anchor, Mapping) or not isinstance(grounding, Mapping):
        raise EvidenceError("a natural-path derivation needs an explicit grounding and anchor")
    body = deepcopy(request)
    if NATURAL_PATH_GROUNDING_KEY in body:
        raise EvidenceError("the grounding is passed apart from the request, never inside it")
    verdict = verify_natural_path_grounding(grounding, anchor)
    if verdict["predicate"] != SHOWN:
        raise EvidenceError(
            "the natural path is not shown -- held, not refused as a failure of the run: "
            + ", ".join(verdict["reasons"])
        )
    if body.get("recorded_at") != verdict["admitted_instant"]:
        raise EvidenceError(
            "natural-path Evidence is recorded at the Kernel's own observation of the run's record "
            f"({verdict['admitted_instant']!r}), never at another instant: {body.get('recorded_at')!r}"
        )
    evidence = _derive(body)
    provenance = evidence.get("verification_result_provenance") or {}
    execution_envelope_id = (grounding.get("execution_envelope") or {}).get(
        "runtime_observation_envelope_id"
    )
    if (
        evidence.get("evidence_position") != CHANGE_FREE_VERIFICATION_EVIDENCE
        or provenance.get("requirement_id") != execution_envelope_id
    ):
        raise EvidenceError(
            "natural-path Evidence must be the Change-Free Verification Evidence of the execution "
            "record's own envelope"
        )
    evidence["evidence_level"] = "E4"
    evidence["natural_path_provenance"] = {
        "admitted_instant": verdict["admitted_instant"],
        "verified_by_kernel": verdict["verified_by_kernel"],
        "premised_by_human": verdict["premised_by_human"],
    }
    return _finalize(evidence)


def derive_evidence(request: dict[str, Any]) -> dict[str, Any]:
    """Return one canonical Evidence record for one grounded request.

    The returned record is schema-valid and content-addressed: the same grounded observation
    always produces the same ``evidence_id``. *request* is never mutated.

    Every refusal leaves here as an :class:`EvidenceError`. The owners one layer down speak
    their own vocabularies -- Observation, Change, Authority, Difference readability and
    canonical serialization -- and asking all of them is right. Letting any of them escape
    would make a caller of *Evidence* catch an *Observation* error to learn that its own
    request was malformed. The decisions are delegated. The boundary's vocabulary is not.
    """

    try:
        if isinstance(request, Mapping) and NATURAL_PATH_GROUNDING_KEY in request:
            # The generic entry never yields E4 (Issue #128): a grounding with a self-chosen key
            # and a self-consistent set is refused here, whatever it contains.
            raise EvidenceError(
                "a natural_path_grounding reaches Evidence only through the Runtime natural-path "
                "handoff -- the generic request entry never derives E4"
            )
        if isinstance(request, Mapping) and NATURAL_PATH_REF_KEY in request:
            # Issue #128 stage 2c: a stored natural-path request is reproduced only by the Runtime
            # handoff, from the Store and a fresh Boot -- held here, never judged.
            raise NaturalPathReproductionHeld(
                "a natural_path_ref request is reproduced only through the Runtime natural-path "
                "handoff (REPRODUCE) -- held by the generic entry"
            )
        return _derive(request)
    except EvidenceError:
        raise
    except (
        ObservationError,
        ChangeError,
        AuthorityError,
        DifferenceError,
        CanonicalizationError,
    ) as error:
        raise EvidenceError(str(error)) from error


def derive_request_difference(request: dict[str, Any]) -> dict[str, Any]:
    """Reproduce the canonical Difference *request* would be about, without deriving Evidence.

    Runs the identical two reproduction steps :func:`derive_evidence` itself performs before
    constructing any Evidence record: mint the Observation from *request*'s own
    ``observation_request`` through the real Observation owner, then derive the Difference this
    Evidence would be about from *request*'s own ``difference_request`` and that minted
    Observation's bundle, through the real Difference owner. Neither owner is reimplemented or
    second-guessed here -- this is the same reproduction, reached earlier, for a narrower
    question ("which Difference would this request bind to?") that a caller sometimes needs
    answered *before* committing to derive the full record.

    Model Runtime's own Evidence handoff is exactly such a caller (Structural Review Round 2,
    P16-R2-F2): it must refuse a same-project Difference-A-execution-paired-with-Difference-B
    Evidence request before ``derive_evidence`` is ever reached, not merely after -- which
    requires reproducing the request's own Difference on its own, through this one factored
    preflight, rather than a second, divergent Difference derivation.

    Raises the identical :class:`EvidenceError` vocabulary :func:`derive_evidence` itself raises
    for a malformed *request* -- this is not a second admission surface, it is the same one.
    """

    try:
        shaped = _require_request_shape(deepcopy(request))
        bundle, _observation = _minted_observation(
            shaped["observation_request"], "observation_request"
        )
        return _derived_difference(shaped["difference_request"], bundle)
    except EvidenceError:
        raise
    except (
        ObservationError,
        ChangeError,
        AuthorityError,
        DifferenceError,
        CanonicalizationError,
    ) as error:
        raise EvidenceError(str(error)) from error


def _natural_path_request_key(request: Mapping[str, Any]) -> str:
    try:
        return hashlib.sha256(canonical_json_bytes(dict(request))).hexdigest()
    except (CanonicalizationError, TypeError, ValueError) as error:
        raise NaturalPathReproductionHeld(
            f"a natural-path request is not canonically readable: {error}"
        ) from error


def _require_bound_reproduction(request: Mapping[str, Any], record: Any) -> None:
    """Hold unless *record* is the E4 Evidence *request* itself reproduces (Issue #128 stage 2c).

    The handoff is the only producer; this check makes sure what reaches an evaluation is bound to
    the exact request it stands for and to that request's own Difference -- a reproduction made for
    another request, another Difference, another execution record or another instant is held."""

    ref = request.get(NATURAL_PATH_REF_KEY)
    if not isinstance(ref, Mapping) or not isinstance(record, Mapping):
        raise NaturalPathReproductionHeld("a natural-path reproduction is missing its request or record")
    record = dict(record)
    provenance = record.get("natural_path_provenance")
    if record.get("evidence_level") != "E4" or not isinstance(provenance, Mapping):
        raise NaturalPathReproductionHeld("a natural-path reproduction is not natural-path Evidence")
    try:
        _validate(record, "evidence.schema.json", EVIDENCE_SCHEMA_BASE, "natural-path reproduction")
        unchanged = record.get("evidence_semantic_fingerprint") == evidence_semantic_fingerprint(
            record
        ) and record.get("evidence_id") == evidence_id(record)
    except (EvidenceError, CanonicalizationError, KeyError, TypeError, ValueError) as error:
        raise NaturalPathReproductionHeld(
            f"a natural-path reproduction is not a readable Evidence record: {error}"
        ) from error
    if not unchanged:
        raise NaturalPathReproductionHeld(
            "a natural-path reproduction does not hash to its own Evidence identity"
        )
    if record.get("evidence_position") != CHANGE_FREE_VERIFICATION_EVIDENCE:
        raise NaturalPathReproductionHeld(
            "a natural-path reproduction is not Change-Free Verification Evidence"
        )
    recorded_at = request.get("recorded_at")
    if record.get("timestamp") != recorded_at or provenance.get("admitted_instant") != recorded_at:
        raise NaturalPathReproductionHeld(
            "a natural-path reproduction is not recorded at the instant its request names"
        )
    if (record.get("verification_result_provenance") or {}).get("requirement_id") != ref.get(
        "execution_envelope_id"
    ):
        raise NaturalPathReproductionHeld(
            "a natural-path reproduction verifies another execution record than its request names"
        )
    body = {k: v for k, v in request.items() if k != NATURAL_PATH_REF_KEY}
    try:
        difference = derive_request_difference(body)
    except EvidenceError as error:
        raise NaturalPathReproductionHeld(
            f"a natural-path request does not reproduce its own Difference: {error}"
        ) from error
    if (record.get("difference_ref") or {}).get("id") != difference.get("difference_id"):
        raise NaturalPathReproductionHeld(
            "a natural-path reproduction is about another Difference than its request"
        )


class _NaturalPathReproductions:
    """E4 records the canonical Reflow re-derived through the Runtime handoff (REPRODUCE), each
    keyed by the exact request it was derived from -- Issue #128 stage 2c.

    Internal: never a field of a public request and never a parameter of a public function. Its one
    constructor is ``reflow.route``, which holds the Store and Boots the Project through the handoff
    (a static contract test holds that call site); every evaluation that reads it re-checks the
    binding of each record to the request it is looked up for."""

    __slots__ = ("_by_key",)

    def __init__(self, pairs: Iterable[tuple[Mapping[str, Any], Mapping[str, Any]]]) -> None:
        by_key: dict[str, dict[str, Any]] = {}
        for request, record in pairs:
            _require_bound_reproduction(request, record)
            by_key[_natural_path_request_key(request)] = deepcopy(dict(record))
        self._by_key = by_key

    def records(self) -> list[dict[str, Any]]:
        return [deepcopy(record) for _, record in sorted(self._by_key.items())]

    def reproduce(self, request: Mapping[str, Any]) -> dict[str, Any]:
        record = self._by_key.get(_natural_path_request_key(request))
        if record is None:
            raise NaturalPathReproductionHeld(
                "no natural-path reproduction was made for this exact request -- held"
            )
        _require_bound_reproduction(request, record)
        return deepcopy(record)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _NaturalPathReproductions) and self._by_key == other._by_key

    __hash__ = None  # type: ignore[assignment]


def _reproduce_evidence(
    request: Any, natural_path_reproductions: _NaturalPathReproductions | None
) -> dict[str, Any]:
    """Reproduce one Evidence request: the generic deriver, or -- for a natural-path request --
    the reproduction the canonical Reflow made through the Runtime handoff. Without one, held."""

    if isinstance(request, Mapping) and NATURAL_PATH_REF_KEY in request:
        if natural_path_reproductions is None:
            raise NaturalPathReproductionHeld(
                "a natural_path_ref request is reproduced only through the Runtime natural-path "
                "handoff (REPRODUCE), which this route does not reach -- held"
            )
        return natural_path_reproductions.reproduce(request)
    return derive_evidence(request)


def resolve_terminal_reason_evidence(
    refs: list[Any],
    requests: list[Any],
    *,
    difference: dict[str, Any],
) -> list[dict[str, Any]]:
    """Return the real, verified terminal reason Evidence *refs* names -- R8-F3.

    Reflow's own terminal reason binding (a non-``CLOSED`` Closure Evaluation's
    ``terminal_reason_evidence_refs``) used to stop at "Evidence ID regeneration and
    reference-set equality": every *request* reproduces through :func:`derive_evidence`
    (never a second, Reflow-owned producer) and the reproduced id set exactly matches
    *refs* -- but nothing checked that a reproduced, genuinely-real record actually says
    anything about *this* Difference, or actually names a problem at all. A legitimate
    Evidence record about a *different* Difference, correctly reproduced and correctly
    self-consistent, satisfied that check just as well as one about the right Difference --
    a caller could reuse any real terminal reason Evidence it happened to hold as an excuse
    for an unrelated Difference's own BLOCKED/RETAINED/STALE/NOT_SATISFIED/CONTRADICTED
    result.

    Two real, CLAIM-grounded checks close that gap, applied to every reproduced record: its
    own ``difference_ref.id`` (the field Evidence's own producer derives from the Difference
    it was actually constructed against -- "the binding sufficiency rests on", per
    :mod:`evidence.engine`'s own ``_common``) must equal *difference*'s ``difference_id``,
    and its own ``target.project_id`` must equal *difference*'s ``project_id``. Together
    these are exactly the fields ``_common`` derives from the real Observation/Difference
    this record was actually constructed against, never a caller-suppliable label -- a
    record about a different Difference, or a different project, fails closed here
    regardless of how correctly it otherwise reproduces.

    Disclosed, not silently narrowed (R8-F1's own SEMANTIC_DECISION_REQUIRED discipline,
    applied here): the adoption's third, deeper ask -- that the record's content "actually
    supports the real terminal status/blocker/failure class" -- is not implemented as a
    check against Evidence's own ``status`` enum. A first attempt did try exactly that
    (refusing ``COMPLETE``, reasoning that Evidence reporting no problem cannot excuse one);
    it does not hold: a genuinely COMPLETE Observation that simply reports a Target-unmet
    fact is an entirely legitimate NOT_SATISFIED/BLOCKED terminal reason, and Evidence's
    ``status`` (which ``derive_differences`` even requires to be ``COMPLETE`` or
    ``CONFLICTED`` before it will admit a KNOWN observed state at all, whenever the
    Observation carries a positive Fact -- see ``difference/engine.py``'s own
    ``_observed_projection``) is a description of the *observation process*, not of whether
    the Target it observed was satisfied. Neither ``CLOSURE_POLICY.md`` nor the Evidence
    schema names any enum mapping from a Closure Evaluation ``result``
    (``BLOCKED``/``RETAINED``/``STALE``/``NOT_SATISFIED``/``CONTRADICTED``) to a required
    Evidence ``status`` -- inventing one would be exactly the guessed formula the Round 8
    adoption forbids, and this vertical's own retained fixtures show it would reject the
    ordinary case. That gap is named here for SHUKOU rather than resolved by a check that
    would silently narrow CLOSED's own reachable neighbor states.

    This is the one shared resolver Closure Evaluation (``reflow/closure.py``), the atomic
    preflight re-resolution and admitted-record persistence (``reflow/route.py``) all call,
    rather than three independent re-implementations of the same rule (R8-F1/R7's own
    established discipline) -- Evidence remains the sole producer either way; this module
    never becomes a second one, and Reflow never re-derives what a genuine record's content
    already says.

    Raises :class:`EvidenceError` on any reproduction failure, set mismatch, or content
    disagreement; returns the reproduced records (already schema-valid, already
    content-address-verified by :func:`derive_evidence` itself) otherwise.
    """

    return _resolve_terminal_reason_evidence(
        refs, requests, difference=difference, natural_path_reproductions=None
    )


def _resolve_terminal_reason_evidence(
    refs: list[Any],
    requests: list[Any],
    *,
    difference: dict[str, Any],
    natural_path_reproductions: _NaturalPathReproductions | None,
) -> list[dict[str, Any]]:
    """:func:`resolve_terminal_reason_evidence`, with the natural-path reproductions only the
    canonical Reflow holds (Issue #128 stage 2c). The public resolver passes none, so a natural-path
    request is held there."""

    reproduced = [_reproduce_evidence(item, natural_path_reproductions) for item in requests]
    reproduced_ids = {record["evidence_id"] for record in reproduced}
    declared_ids = {ref.get("id") for ref in refs if isinstance(ref, dict)}
    if reproduced_ids != declared_ids:
        raise EvidenceError(
            "terminal_reason_evidence_refs does not exactly match the reproduced terminal "
            "reason Evidence (substitution, omission or duplication)"
        )
    for record in reproduced:
        if record["difference_ref"]["id"] != difference["difference_id"]:
            raise EvidenceError(
                "terminal reason Evidence names a different Difference than the one this "
                "Closure Evaluation is actually for"
            )
        if record["target"]["project_id"] != difference["project_id"]:
            raise EvidenceError(
                "terminal reason Evidence names a different project than the one this "
                "Closure Evaluation is actually for"
            )
    return reproduced


def _derive(request: dict[str, Any]) -> dict[str, Any]:
    request = deepcopy(request)
    shaped = _require_request_shape(request)

    # --- the grounding observation -------------------------------------------- #
    #
    # Reproduced, not supplied. This runs first and unconditionally: if a later admission
    # could refuse ahead of it, the shape of a caller-supplied value would decide whether
    # the canonical Observation ever ran, which is the same defect as trusting the caller,
    # wearing a different hat.
    bundle, observation = _minted_observation(shaped["observation_request"], "observation_request")

    # --- the Difference this Evidence is about -------------------------------- #
    #
    # Derived, from the Observation just reproduced, by the Difference producer. 第27条 puts
    # Observation Evidence *behind* a Difference -- it is what "before state と Difference を
    # 裏付ける証拠" means -- so an Evidence record that named no Difference was not a weaker
    # binding, it was no binding at all.
    difference = _derived_difference(shaped["difference_request"], bundle)
    if {"kind": "observation", "id": observation["observation_id"]} not in (
        difference["observation_refs"]
    ):
        raise EvidenceError(
            "the derived Difference does not cite the Observation this Evidence records: "
            f"{observation['observation_id']}"
        )

    change_request = shaped["change_request"]
    post_change_request = shaped["post_change_observation_request"]
    verification_request = shaped["verification_observation_request"]
    verification_result_provenance = shaped["verification_result_provenance"]

    # --- position ------------------------------------------------------------- #
    #
    # 第27条 separates its positions, and this is where the separation is made. It is made
    # from what the request *contains*, so none can be crossed: a record cannot be
    # Observation Evidence carrying a Change, it cannot be Change Result Evidence carrying no
    # Change, and it cannot carry both a Change and a change-free verification at once (R6-F1b
    # -- CHANGE_BOUND and CHANGE_FREE are CLOSURE_POLICY.md §6's own mutually exclusive rows).
    #
    # P13-R6 adds a fourth: ``verification_result_provenance`` may be non-null only on the
    # position it names, CHANGE_FREE_VERIFICATION_EVIDENCE. It is refused here, in the
    # engine's own vocabulary, rather than left to surface only as a schema-validation
    # failure on the finished record -- a caller attaching a Verification Result's provenance
    # to an Observation Evidence or Change Result Evidence request is a request the engine
    # itself can see is misdirected, before any record is built.
    #
    # P13-R6-R1: on the one position that admits it, ``verification_result_provenance`` is
    # not merely admissible -- it is required. A Change-Free Verification Evidence record
    # with no provenance is exactly the shape ADOPT_P13_R6_PROVENANCE_COMPLETE_EVIDENCE_
    # HANDOFF closed; that requirement is now enforced by this engine's own public surface,
    # not deferred to whichever caller happens to route through the Independent Verification
    # handoff. There is no compatibility exception for a caller that predates this field.
    if change_request is None:
        if post_change_request is not None:
            raise EvidenceError(
                "a post-change Observation was supplied without a Change: Observation "
                "Evidence records one observation, and a re-observation after a Change that "
                "is not named here is a Change Result Evidence request missing its Change"
            )
        if verification_request is not None:
            if verification_result_provenance is None:
                raise EvidenceError(
                    "verification_result_provenance is required on Change-Free "
                    "Verification Evidence: this position must carry the complete "
                    "ten-field VerificationResult provenance projection, never null"
                )
            return _change_free_verification_evidence(
                shaped,
                observation,
                difference,
                verification_request,
                verification_result_provenance,
            )
        if verification_result_provenance is not None:
            raise EvidenceError(
                "verification_result_provenance was supplied without a change-free "
                "verification Observation: Observation Evidence carries no Verification "
                "Result provenance"
            )
        return _observation_evidence(shaped, observation, difference)

    if verification_request is not None:
        raise EvidenceError(
            "a verification Observation was supplied together with a Change: "
            "CHANGE_BOUND and CHANGE_FREE are mutually exclusive resolution modes, so one "
            "Evidence request cannot carry both a Change and a change-free verification"
        )

    if verification_result_provenance is not None:
        raise EvidenceError(
            "verification_result_provenance was supplied together with a Change: Change "
            "Result Evidence carries no Verification Result provenance"
        )

    # Q3-A. This is the refusal, and it comes before anything is built, because the record
    # being refused is one that would be false rather than one that is malformed.
    if post_change_request is None:
        raise UngroundedChangeResultEvidenceError(
            "Change Result Evidence requires a post-change Observation to record. v0.1 has "
            "no executor, change.schema.json pins execution_result to null, and an "
            "AUTHORIZED Change is not an EXECUTED one, so there is no result here to "
            "observe. Record the situation as Observation Evidence -- UNKNOWN, BLOCKED or "
            "INCOMPLETE is a truthful status and is not a weaker record than a false one"
        )
    return _change_result_evidence(
        shaped, observation, difference, change_request, post_change_request
    )


def _finalize(evidence: dict[str, Any]) -> dict[str, Any]:
    evidence["evidence_semantic_fingerprint"] = evidence_semantic_fingerprint(evidence)
    evidence["evidence_id"] = evidence_id(evidence)
    _validate(evidence, "evidence.schema.json", EVIDENCE_SCHEMA_BASE, "generated evidence")
    return evidence


def _require_recorded_after(recorded_at: Any, observation: dict[str, Any]) -> str:
    """Return the admitted recording instant once it is not before what it records.

    The instant is an input rather than a reading, and this is the one thing that can be
    checked about it without a clock: an Evidence record cannot have been written before the
    Observation it describes finished.

    The comparison goes through ``observation.boundary.instant``, the repository's canonical
    parser, rather than comparing the strings. Lexicographic order looks exact for a
    fixed-width UTC form and is not, because ``common/timestamp.schema.json`` admits optional
    fractional seconds: ``...00.5Z`` sorts *before* ``...00Z`` on ``'.' < 'Z'`` while being
    half a second later. A guard that is wrong on the values it was written to order is worse
    than no guard.
    """

    if not isinstance(recorded_at, str) or not recorded_at:
        raise EvidenceError("recorded_at must be an explicit canonical UTC timestamp")
    ended_at = observation["time_boundary"]["observation_ended_at"]
    try:
        recorded = instant(recorded_at)
        ended = instant(ended_at)
    except ValueError as error:
        raise EvidenceError(f"recorded_at is not a canonical UTC instant: {error}") from error
    if recorded < ended:
        raise EvidenceError(
            f"recorded_at {recorded_at!r} precedes the end of the Observation it records "
            f"({ended_at!r})"
        )
    return recorded_at


def _common(
    shaped: dict[str, Any],
    grounding: dict[str, Any],
    difference: dict[str, Any],
) -> dict[str, Any]:
    """Return the fields both positions share, derived from the canonical records."""

    artifacts = _artifact_references(shaped["artifact_references"])
    remaining = _typed_references(
        shaped["remaining_difference_refs"], "difference", "remaining_difference_refs"
    )
    difference_ref = {"kind": "difference", "id": difference["difference_id"]}
    if difference_ref in remaining:
        raise EvidenceError(
            "remaining_difference_refs names the Difference this Evidence is about: "
            f"{difference['difference_id']}"
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "evidence_id": "",
        "timestamp": _require_recorded_after(shaped["recorded_at"], grounding),
        "target": {
            "project_id": grounding["project_id"],
            "target_identity": grounding["target"]["target_identity"],
            "kind": grounding["target"]["kind"],
        },
        # Derived, not named. This is the binding sufficiency rests on: it is what stops an
        # Evidence record about one Difference from being counted toward another.
        "difference_ref": difference_ref,
        # Both values are the Observation Engine's, and it validated the reference against
        # the declared Scope before minting the record (``observe`` refuses a method outside
        # it). 第28条's closing line asks State to be held by reference rather than embedded;
        # the same applies to a method.
        "observation_method": {
            "method_ref": deepcopy(grounding["method_ref"]),
            "normalization_profile": grounding["normalization_profile"],
        },
        "observed_result": _observed_result(grounding),
        # Carried through from the Observation owner. Evidence does not re-derive a status:
        # a second status deriver is one that can disagree with the first.
        "status": grounding["status"],
        "artifact_references": {"collection_kind": "UNORDERED_SET", "members": artifacts},
        "remaining_differences": {"collection_kind": "UNORDERED_SET", "members": remaining},
        # From the canonical records and from nothing on this request. Note in particular
        # that ``artifacts`` is not an input: attaching a reference to content nobody
        # verified used to lift E0 to E1, and now lifts nothing.
        "evidence_level": derive_level(grounding),
        # Overridden only by ``_change_free_verification_evidence``, the one position this
        # field is admissible on. ``None`` here is not "not yet filled in" -- it is the
        # correct final value for both other positions (Q1-A + Q1-ii).
        "verification_result_provenance": None,
        "evidence_semantic_fingerprint": "",
    }


def _lineage(shaped: dict[str, Any], derived_from: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "derived_from": {
            "collection_kind": "UNORDERED_SET",
            "members": sorted(derived_from, key=lambda item: (item["kind"], item["id"])),
        },
        "predecessor_evidence_refs": {
            "collection_kind": "UNORDERED_SET",
            "members": _typed_references(
                shaped["predecessor_evidence_refs"],
                EVIDENCE_REFERENCE_KIND,
                "predecessor_evidence_refs",
            ),
        },
    }


def _observation_evidence(
    shaped: dict[str, Any],
    observation: dict[str, Any],
    difference: dict[str, Any],
) -> dict[str, Any]:
    """Return Observation Evidence: 第27条's first position, before any Change exists.

    ``after_state``, ``change_identity``, ``authority_used`` and ``expected_result`` are
    ``null``. Q1-C -- reading ``after_state`` as equal to ``before_state`` because nothing
    changed -- is not taken: "nothing changed" is a claim about a second point in time, and
    a second point in time requires a second observation. This record has one.
    """

    evidence = _common(shaped, observation, difference)
    evidence.update(
        {
            "evidence_position": OBSERVATION_EVIDENCE,
            "before_state": _state_binding(observation),
            "change_identity": None,
            "authority_used": None,
            "after_state": None,
            "expected_result": None,
            "lineage": _lineage(
                shaped,
                [
                    {"kind": "observation", "id": observation["observation_id"]},
                    {"kind": "difference", "id": difference["difference_id"]},
                ],
            ),
        }
    )
    return _finalize(evidence)


def _change_free_verification_evidence(
    shaped: dict[str, Any],
    before_observation: dict[str, Any],
    difference: dict[str, Any],
    verification_request: Any,
    verification_result_provenance: Any,
) -> dict[str, Any]:
    """Return Change-Free Verification Evidence: CLOSURE_POLICY.md §6's ``CHANGE_FREE`` row
    (R6-F1b) -- "independent after-state Observation Evidence proves the Target directly",
    with no Change and no Authority decision anywhere in this mode.

    What this record proves is exactly one thing: a second, independent Observation of the
    Target was made. It does not prove any Change occurred (none is claimed), and it does
    not decide whether what was observed satisfies anything -- that is still Difference's
    own Closure Evaluation, reading this record's ``after_state`` the same way it already
    reads Change Result Evidence's.

    ``verification_result_provenance`` is carried through from the request unchanged (P13-R6),
    and is required here (P13-R6-R1): this position is the one place it is admissible, and
    this engine's own caller (``_derive``) has already refused to reach this function at all
    with a null value. This engine does not construct the projection itself -- that is
    Independent Verification's handoff's own responsibility (``evidence_handoff.py``), which
    is the one caller positioned to know the real ``VerificationResult`` this Evidence is
    being derived for -- but every caller of this position, handoff or otherwise, must supply
    a complete one; there is no compatibility exception for a caller that predates this field.
    """

    _, verification_observation = _minted_observation(
        verification_request, "verification_observation_request"
    )

    # Independence, in the identical sense CLOSURE_POLICY.md §4 gives Change Result Evidence:
    # the base Observation cannot stand in as its own verification.
    if verification_observation["observation_id"] == before_observation["observation_id"]:
        raise EvidenceError(
            "the verification Observation is the same Observation as the base one: an "
            "independent verification must be a second observation"
        )

    # R7-F2: CLOSURE_POLICY.md §6's CHANGE_FREE row requires "independent after-state
    # Observation Evidence proves the Target directly" -- the same Target this record's
    # own Difference is about, not some other one a caller's verification_request happens
    # to name. ``difference`` is already derived from, and bound to, ``before_observation``
    # (``_derived_difference`` requires the Difference's own ``observation_refs`` name it),
    # so requiring the verification Observation's own project/target to match
    # ``before_observation``'s exactly also transitively binds it to the Difference's real
    # Target -- Evidence's own ownership boundary, never a second check duplicated by a
    # caller elsewhere.
    if (
        verification_observation["project_id"] != before_observation["project_id"]
        or verification_observation["target"] != before_observation["target"]
    ):
        raise EvidenceError(
            "the verification Observation's project/target does not match the base "
            "Observation's: change-free verification Evidence must prove the same Target "
            "this Evidence's own Difference is about, not a foreign one"
        )

    evidence = _common(shaped, verification_observation, difference)
    evidence.update(
        {
            "evidence_position": CHANGE_FREE_VERIFICATION_EVIDENCE,
            "before_state": _state_binding(before_observation),
            "change_identity": None,
            "authority_used": None,
            "after_state": _state_binding(verification_observation),
            "expected_result": None,
            "verification_result_provenance": deepcopy(verification_result_provenance),
            "lineage": _lineage(
                shaped,
                [
                    {"kind": "observation", "id": before_observation["observation_id"]},
                    {"kind": "observation", "id": verification_observation["observation_id"]},
                    {"kind": "difference", "id": difference["difference_id"]},
                ],
            ),
        }
    )
    return _finalize(evidence)


def _change_result_evidence(
    shaped: dict[str, Any],
    before_observation: dict[str, Any],
    difference: dict[str, Any],
    change_request: Any,
    post_change_request: Any,
) -> dict[str, Any]:
    """Return Change Result Evidence: 第27条's second position, grounded in re-observation.

    What this record proves is exactly one thing: an after-state was observed. It does not
    prove the Change ran, and it does not prove the Change caused what was seen.

    ```text
    POST_CHANGE_OBSERVATION
    != EXECUTION_RECEIPT
    != CAUSALITY_PROOF
    != E4_PROOF
    ```

    Both refusals to the contrary are structural rather than documentary.
    ``causality_claimed`` and ``execution_receipt_present`` are pinned ``false`` by the
    schema, so no record can carry the opposite; and the level still comes from the method
    class, so a re-observation cannot become 自然経路実行 by being a re-observation.
    """

    # Reproduced through the canonical Change deriver, which itself reproduces the Authority
    # decision through the canonical evaluator. Evidence therefore inherits Phase 5's
    # provenance rather than restating it, and there is no supplied Change to forge.
    change = _delegate(derive_change, change_request, "change_request")
    decision = require_object(
        require_object(change_request, "change_request")["authority_decision"],
        "change_request.authority_decision",
    )

    # The Change must be about the Difference this Evidence is about. Both are derived --
    # the Difference from this record's own Observation, the Change from the Authority
    # decision -- so this is two independent derivations being required to agree, not a
    # caller's two labels being compared.
    if change["difference_ref"]["id"] != difference["difference_id"]:
        raise EvidenceError(
            "the Change was authorized for a different Difference than the one this Evidence "
            f"records: {change['difference_ref']['id']} != {difference['difference_id']}"
        )

    # There is deliberately no comparison of the before-Observation's State binding against
    # the Change's here, and its absence is the point. Once the Change is for the derived
    # Difference, three owners have already forced them equal: the Difference producer binds
    # the Difference to the State its Observation observed, Authority refuses a decision whose
    # evaluated State is not the Difference's (``StaleAuthorityInputError``), and the Change
    # reads its before-State from that decision. A comparison here could not fail on any
    # input, and a check that cannot fail reads as protection and provides none.
    # ``test_the_change_before_state_agrees_by_construction`` holds the three owners to it.

    _, after_observation = _minted_observation(
        post_change_request, "post_change_observation_request"
    )

    # Independence, in the sense CLOSURE_POLICY.md §4 gives it: the Change must not supply
    # its own success flag. The before-picture is not a re-observation, so the same
    # Observation cannot stand on both sides -- that would be the Change certifying itself
    # with the very record that motivated it.
    if after_observation["observation_id"] == before_observation["observation_id"]:
        raise EvidenceError(
            "the post-change Observation is the same Observation as the before-state one: a "
            "re-observation must be a second observation"
        )
    if after_observation["state_revision_observed"] < change["expected_state_revision"]:
        raise EvidenceError(
            "the post-change Observation observed a State revision earlier than the one the "
            f"Change was authorized against: {after_observation['state_revision_observed']} "
            f"< {change['expected_state_revision']}"
        )

    # The level and the status come from the *re-observation*, because the re-observation is
    # what this record evidences. Reading them from the before-picture would let a complete
    # observation of the old state stand in for a missing observation of the new one.
    evidence = _common(shaped, after_observation, difference)
    evidence.update(
        {
            "evidence_position": CHANGE_RESULT_EVIDENCE,
            "before_state": _state_binding(before_observation),
            "change_identity": {
                "kind": "change",
                "id": change["change_id"],
                "change_semantic_fingerprint": change["change_semantic_fingerprint"],
                "idempotency_key": change["idempotency_key"],
                "execution_result": change["execution_result"],
                "causality_claimed": False,
            },
            "authority_used": {
                "kind": "authority_decision",
                "id": decision["authority_decision_id"],
                "decision": decision["decision"],
                "decision_semantic_fingerprint": decision["decision_semantic_fingerprint"],
            },
            "after_state": _state_binding(after_observation),
            "expected_result": {
                "declared_action": deepcopy(change["action"]),
                "declared_scope": deepcopy(change["scope"]),
                "expected_state_revision": change["expected_state_revision"],
                "causality_claimed": False,
                "execution_receipt_present": False,
            },
            "lineage": _lineage(
                shaped,
                [
                    {"kind": "observation", "id": before_observation["observation_id"]},
                    {"kind": "observation", "id": after_observation["observation_id"]},
                    {"kind": "difference", "id": difference["difference_id"]},
                    {"kind": "change", "id": change["change_id"]},
                    {"kind": "authority_decision", "id": decision["authority_decision_id"]},
                ],
            ),
        }
    )
    return _finalize(evidence)
