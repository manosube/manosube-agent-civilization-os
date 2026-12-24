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

- `derive_evidence(request, *, natural_path_anchor=None)`: the generic entry refuses any request
  carrying `natural_path_grounding`; with an anchor, the grounding is re-verified in full and the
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

