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
