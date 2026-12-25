# Current implementation notes for the fixed-version report

Observed baseline: `4870f3294a419d6fbf15d9159cd6a6e1a5f355ee` (2026-12-25 JST).
Proposed corrections are tracked in Issue #134. This note is a current-code explanation,
not a new experiment or a revision of historical acceptance.

## Fixed analysis and current code are different subjects

The Japanese and English governance-continuity reports and `publication_sources.json`
fix their code analysis to `c8f7cecd13e32133e183df8b2131859c524207b1`.
Their experiment scope, retained results and measurement counts remain unchanged.
Their G19 paragraph distinguishes live Git resolution from the fixed invariant registry;
it must not be read as saying that current G19 has no source-provenance verification.

Current `reflow/closure.py` requires `kernel_source_ref` and `kernel_source_witness`
when candidate Invariant bindings are present. `reflow/git_witness.py` verifies supplied
immutable commit/tree/path/blob bytes against the exact declared commit/tree and the
pinned `00_KERNEL/KERNEL_INVARIANTS.md` blob. It reads no live repository or remote Git
service. Source consistency does not authenticate remote ownership or prove the truth of
an environmental observation. Candidate identity, definition digests and evaluation are
separate checks. Issue #134 corrects a stale module docstring that described this witness
verification as unimplemented; the verifier's behavior is unchanged.

The G9 non-null `required_observation_scope` limitation remains. A passing test suite
does not mean that all Evidence levels can be derived: the baseline derives E0, E1 and
E4 through their prescribed paths, while E2, E3, E5 and E6 remain unsupported predicates.

## Remaining differences and existing owners

| Difference | Existing work / evidence scope |
|---|---|
| Backend placement depends on cwd; stale current-code explanation | Issue #134: bounded correction and regression, pending Human acceptance and merge |
| E4 reproduction through closure and persistence | Issue #128 / PR #132, observed head `cc6c047aa4fa381cdd4d6bd42b8693dcc707f7d0`, open and unmerged at inspection; not implemented by #134 |
| Directory listing and Plugin 0.3.0 submission | Issue #126 / PR #133; the observed main's Resume adapter is 0.2.0; a proposed listing is not a published release |
| Independent external operator and project reproduction | Issue #100; maintainer-assisted tests do not replace independent receipts |
| Live operational qualification and comparative effect | Issue #116 and the existing comparison protocols; not established by offline fixtures |

These work units keep their own closure conditions. They are not new gates for the
read-only Plugin or a reinterpretation of the accepted v1 release. #134 does not start
live model work, publish a version, submit to Anthropic, or close another work unit.

## Finite verification of the correction

Run the Store location and Resume adapter regressions, plus the affected Store and G19
tests. Verify that the same absolute inputs restore the same canonical revision and
fingerprint from distinct working directories, and that internal backends are rejected
before directory creation. Coordination ledger appends are distinct from state transitions.
Check static types, lint, schema validation and source impact; combine with #132's exact
head to check shared-file conflicts. Preserve failures and unsupported cases rather than
turning them into a general readiness verdict.
