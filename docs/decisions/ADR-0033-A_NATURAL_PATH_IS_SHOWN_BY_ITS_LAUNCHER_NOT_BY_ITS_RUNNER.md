# ADR-0033 — A natural path is shown by its launcher, not by its runner

**Status:** accepted (stage 1 of 2)
**Bounds:** `evidence/levels.py` (`UNDERIVABLE_REASONS["E4"]`), ADR-0029 §2 (Q2-A), `10_RUNTIME/RUNTIME_CONTRACT.md`.
**Ratified decision:** Issue #128 — structural advisor's judgment (design agreed; the launch path must be
backed by the registered launcher's own record matched on the same run id), and Human final ratification.
**Supersedes no prior finding.** ADR-0029 Q2-A stands: no caller names a level, and the derivation stays at
E1 until the second stage binds this predicate to Kernel-produced records.

## 0. The question

ADR-0029 stopped the derivation at E1 because "v0.1 has no natural-path execution record and the Kernel
defines no predicate for one". Issue #128 defines the predicate. It does not amend 第29条: the scale already
names E4 (自然経路実行); this decision gives it a structural criterion.

## 1. What is decided

```text
RECORD FETCHED          != NATURAL PATH RAN
ISSUER ALLOWED          != LAUNCHED BY THE REGISTERED LAUNCHER
NATURAL PATH RAN        != RESULT MET THE REQUIRED CLAIMS
NATURAL PATH RAN        != CAUSED BY THE CHANGE
```

A natural path is shown only when all hold:

1. both records -- the launch record and the execution record -- were fetched by the Kernel's own
   observation, from a source the binding allows, and the bytes hash to the record's content address;
2. the launch record's issuer and the execution record's issuer are the two parties the binding names for
   this runtime (distinct: a runner cannot launch itself into the natural path), and both records name it;
3. the launch record names a registered launch path and carries the SAME run id as the execution record --
   a run started by hand and declared natural has no such launch record and is not shown;
4. launched ≤ started ≤ ended;
5. the execution record states its effective code and configuration;
6. it states a result, SUCCEEDED or FAILED -- a failed run is still a natural-path run;
7. the run ended, and each record was fetched, within the stated bounds from an admitted instant, and
   none of them after it (a negative age is not fresh); the launch record was fetched no earlier than the
   launch, the execution record no earlier than the run's end;
8. every identifier in the binding's lists, and every identifier a record is matched by, is a non-empty
   string -- a missing id never matches a list.

Any failure is named (`natural_path.REASONS`) and holds the predicate (fail-closed).

## 2. What is not decided here

Correspondence to a Change (`code_contains_change`), whether the result met the required claims, and
causality are separate questions with their own owners. Difference closure stays Difference's.

## 3. Stage 1 and stage 2

**Stage 1 (this ADR's first delivery).** `evidence/natural_path.py` states the predicate as a pure function
(no clock, filesystem, network or environment), with the three counterexamples of the structural review
(manual run declared natural, old run fetched again, another runtime's record reused) and a failed natural
run as tests. It is not a deriver; `DERIVABLE_LEVELS` stays `{E0, E1}`.

**Stage 2.** The predicate's inputs are taken only from Kernel-produced records -- the bound runtime, both
issuers and the launch paths from an ACTIVE, Human-signed runtime deployment declaration; both records
from the Kernel's own runtime observation receipts -- and `derive_evidence` derives E4 when the predicate
holds. A caller-supplied binding or record never reaches the deriver.

## 4. Stage 2 (Issue #128 follow-up judgments)

Ratified in Issue #128 (structural advisor's judgments, Human support):

- **Issuance, not only acquisition.** A record's issuer is shown by the signature of the key the
  Human-signed `natural_path_declaration` names for its role, over the record's canonical body
  (`record_signing_payload` = `canonical_json_bytes(observed_fields minus signature)`, the same
  canonicalization the envelope's `observed_content_fingerprint` is taken over). The body binds the
  record kind, runtime, launch path, run id and the declaration's id and generation. The key custody
  the Kernel cannot verify -- that the launcher key signs only launch records of a registered launch
  -- is a Human premise (`key_custody`), carried apart from what the Kernel verified.
- **Placement (option 1, then A).** The Runtime layer Boots and resolves the committed records and
  the chain history; the Evidence layer re-verifies everything it is handed and remains the only
  level deriver. The generic request entry never yields E4. Reflow's re-derivation of an E4 record
  goes through the Runtime handoff's reproduction mode (stage 2c).
- **Time.** The admitted instant is the execution envelope's own `observed_at`; the Evidence
  timestamp is fixed to it. A generation was in force at `t` by Human-signed instants and the chain's
  order only (`in_force_at`); a boundary instant or an unresolvable history is held. A new
  derivation requires the declarations to be current AND in force at `observed_at`; a reproduction
  requires them to have been in force at `observed_at`.
- **Key.** The Human key is the one the Binding the declaration names restores on a fresh Boot, so a
  legitimate later key rotation does not change a reproduction.

Stage 2 lands in three reviews: 2a (declaration chain, `in_force_at`, pure re-verification), 2b
(Runtime handoff in new and reproduction modes, the E4 entry, `DERIVABLE_LEVELS`, sufficiency), 2c
(Reflow's closure evaluation, persistence and terminal-reason resolver through the handoff).

## 5. Stage 2b delivered

- `derive_evidence(request)` keeps its signature and refuses any request carrying
  `natural_path_grounding`. The one route to E4 is the private `_derive_natural_path_evidence`,
  whose one caller is the Runtime handoff: the grounding is re-verified in full and the
  record is Change-Free Verification Evidence of the execution envelope at level E4, its
  `timestamp` equal to that envelope's `observed_at`, carrying `natural_path_provenance`
  (`admitted_instant`, `verified_by_kernel`, `premised_by_human`). The field joins the identity and
  the semantic fingerprint only when present, so every earlier record keeps its content address.
- `runtime/natural_path_handoff.route_natural_path_to_evidence(store, project_id, request, mode)`:
  resolves every record from the Store by the ids in `natural_path_ref`, Boots each declaration's
  own Binding for the Human key, and establishes the judgement point -- NEW: current generations
  (pointers read before and after resolution) AND in force at `observed_at`; REPRODUCE: in force at
  `observed_at`. It reaches Evidence only through `evidence_handoff`, still the one caller of
  `derive_evidence` in the Runtime package.
- `DERIVABLE_LEVELS = {E0, E1, E4}`; E2, E3, E5, E6 stay unreachable; an E4 floor is decided on the
  Evidence offered.

## 6. Stage 2c delivered: Reflow re-derives E4 through the handoff

Judged on #128 (structural advisor, Human confirmation): the Runtime re-derives, and the result
reaches an internal evaluation path -- never a public request field, never a public parameter.

- A stored natural-path request carries `natural_path_ref` (ids only). The generic deriver, the public
  `evaluate_closure`, the public `evaluate_sufficiency` and the public
  `resolve_terminal_reason_evidence` hold it (`NaturalPathReproductionHeld`): none of them reaches the
  Store, a Boot or the Runtime, so none of them judges it.
- `reflow.route.reflow` re-derives every natural-path request it carries (Change-Free verification,
  terminal reason, Sufficiency, provenance-only) through
  `runtime.natural_path_handoff.route_natural_path_to_evidence` in REPRODUCE mode (option A: the one
  Reflow -> Runtime dependency), into `evidence.engine._NaturalPathReproductions`, which binds each
  record to the exact request it was derived from -- its content address, E4 level, Change-Free
  position, instant, execution record and Difference. Anything else is held.
- The internal paths (`_evaluate_closure`, `_evaluate_sufficiency`,
  `_resolve_terminal_reason_evidence`) read only those reproductions. The atomic preflight
  re-derives through the handoff once more and requires the identical records; persistence admits
  those records. Every path therefore yields the Evidence ID and instant the handoff first derived.
- The public `commit_reflow` refuses a transition that persists natural-path Evidence or rests on it:
  named in a record or in the State's `evidence_refs`, directly or through an evaluation (Closure
  Evaluation, Sufficiency result) it names -- followed into the Store, so an evaluation is judged
  the same inline or by reference. The canonical Reflow commits such a transition through
  `_commit_reproduced_reflow`, which admits only the records it re-derived in this cycle. The
  canonical reopen commits through `_commit_reopen`, which leaves unfollowed only the one Closure
  Evaluation its REOPENED event overturns. Static contract tests hold every one of these call sites.
- NATURAL PATH RAN != RESULT MET THE REQUIRED CLAIMS: a natural run whose result is not `SUCCEEDED`
  is still E4 and may stand as a terminal reason, but G8 fails a closure that rests on it
  (`NATURAL_RUN_DID_NOT_SUCCEED`). No claim-level "success required" exists yet, so every closure
  reads success as required.
- The Reference Closure registry admits `project_binding` in
  `verification_result_provenance.target_refs`: the Runtime handoff's own closed target (Issue #64),
  without which no Runtime-handed Evidence could be persisted by Reflow at all.
