# MANOSUBE Agent Civilization OS

## Repository Architecture — As-built and Target

### Proposed external reproduction correction — Issue #134 (2026-12-25)

Against main `4870f3294a419d6fbf15d9159cd6a6e1a5f355ee`,
`store/file_store.py` replaces its cwd-based backend exclusion with a check on the
resolved backend path: Git working-tree markers (`.git` directory or file) in its
ancestry, plus the supplied MANOSUBE schema/source layout for archives without Git
metadata. A backend inside a working tree remains prohibited even when launched elsewhere;
an external backend below the caller's cwd is admitted. Direct symlink roots are refused
before resolution; parent symlinks are resolved before placement checks. No shell/Git
process, new canonical owner, schema change or state migration is introduced. This is
placement validation, not a new sandbox against concurrent host filesystem mutation.

`reflow/closure.py` changes only its stale G19 module explanation: the existing pure
immutable commit/tree/path/blob witness verification is implemented and remains required
for candidate Invariant bindings. The fixed-version research report retains its original
analysis scope, with a separate current-implementation addendum. No historical measurement
or Human acceptance is upgraded.

Issue #128 / PR #132 remains the owner of E4 reproduction through Reflow and persistence.
This work changes neither that behavior nor its acceptance criteria. The shared files are
limited to this architecture section and G19's docstring, separate from #132's code hunks;
integration must be checked against the exact PR head before merge. Test success here is
not independent external adoption, E5/E6, production qualification, or directory acceptance.

### Proposed architecture delta for external evaluation (2026-10-09)

Relative to `dd79f7e20b2835e8b709548fe15fb3d4d832d013`, the CLI adds an explicit manifest
adapter to existing Binding genesis. No new canonical state owner is introduced.
The controlled filesystem adapter uses POSIX directory descriptors, refuses symlink
traversal and multiply-linked write targets, and atomically replaces validated leaves.
Operational review writes are classified by exact function so unrelated filesystem
writers remain visible to topology verification. Quality CI partitions collected tests
deterministically into four shards and evaluates coverage on the combined result.
The minimal example calls installed production interfaces with labelled fixture data;
the closure-control measurements are regression evidence, not an agent comparison.


```text
DOC_TYPE=REPOSITORY_ARCHITECTURE
DOCUMENT_ID=REPOSITORY-ARCHITECTURE-0001
SYSTEM=MANOSUBE_AGENT_CIVILIZATION_OS
STATUS=DATED_ARCHITECTURE_PROJECTION
SOURCE_AUTHORITY_CLASS=OBSERVED_AS_BUILT_PLUS_HUMAN_RATIFIED_TARGET
HUMAN_AUTHORITY=SHUKOU
REPOSITORY=manosube/manosube-agent-civilization-os
DEFAULT_BRANCH=main
OBSERVED_AT_UTC=2026-09-07T10:42:45Z
AS_BUILT_REF=1d41f7d1e79441249382be07e8d8dbed618331c8
IN_FLIGHT_REF=46975506299ada4cc5708b559d7de734cb05236f
AS_BUILT_TREE_COMPLETE=true
TARGET_TREE_IS_NOT_IMPLEMENTATION_EVIDENCE=true
```

---

# 0. Purpose

本書は、MANOSUBE Agent Civilization OSのrepository architectureを、次の二つのviewに分離して記録する。

```text
AS_BUILT_ARCHITECTURE
= specified repository refに実在するfile、directory、packageおよびdependency surface

TARGET_ARCHITECTURE
= Human-ratified ConstitutionとCanonical Roadmapが要求する責務、境界および依存方向
```

本書は、directory名を完成の代理指標にしない。

```text
DIRECTORY_PRESENT
≠ CAPABILITY_IMPLEMENTED

TARGET_DIRECTORY_LISTED
≠ DIRECTORY_PRESENT

TEST_DIRECTORY_PRESENT
≠ PHASE_ACCEPTED

EQUIVALENT_PLACEMENT
≠ CONSTITUTIONAL_VIOLATION
```

現在Phase、Issue、Pull Request、review、test countおよびmerge permissionは、`03_CURRENT_DEVELOPMENT_STATE.md`が所有する。Phaseごとの恒久的な受入履歴は、`05_PHASE_ACCEPTANCE_LEDGER.md`が所有する。

---

# 1. Observation boundary

## 1.1 Accepted as-built ref

| Field | Observed value |
|---|---|
| Repository | [`manosube/manosube-agent-civilization-os`](https://github.com/manosube/manosube-agent-civilization-os) |
| Default branch | `main` |
| Observed commit | [`1d41f7d1e79441249382be07e8d8dbed618331c8`](https://github.com/manosube/manosube-agent-civilization-os/commit/1d41f7d1e79441249382be07e8d8dbed618331c8) |
| Tree traversal | Recursive and untruncated |
| Tree entries | 547 |
| Blob entries | 443 |
| Directory entries | 104 |

```text
AS_BUILT_MEANS=EXISTS_ON_ACCEPTED_MAIN_REF
AS_BUILT_DOES_NOT_INCLUDE=OPEN_PR_CONTENT
```

## 1.2 In-flight architecture overlay

Phase 13のopen PR #52は、accepted mainとは別viewとして観測する。

| Field | Observed value |
|---|---|
| Pull Request | [#52](https://github.com/manosube/manosube-agent-civilization-os/pull/52) |
| Head | [`46975506299ada4cc5708b559d7de734cb05236f`](https://github.com/manosube/manosube-agent-civilization-os/commit/46975506299ada4cc5708b559d7de734cb05236f) |
| Tree traversal | Recursive and untruncated |
| Tree entries | 528 |
| Blob entries | 424 |
| Directory entries | 104 |
| Relationship to main | Additive overlay; no removed paths observed |

```text
IN_FLIGHT_ARCHITECTURE
≠ AS_BUILT_ACCEPTED_ARCHITECTURE

OPEN_PR_PATH
≠ MERGED_PATH
```

---

# 2. Three-world architecture

Repositoryの形は、憲法が定める三つのworldを支えなければならない。

| World | Responsibility | Repository expression |
|---|---|---|
| Kernel Source World | Constitution、schema、contract、deterministic engine、verification | repository source tree |
| Canonical State World | BindingされたProjectのState、Difference、Change、Evidence、Lineage | one Store ownerを通じたproject-local persistent state |
| Adapter World | Kernelと外界の交換可能な接続 | later adapters and projections |

```text
KERNEL_SOURCE_WORLD
≠ CANONICAL_STATE_WORLD
≠ ADAPTER_WORLD
```

OS sourceと対象Projectの実データも分離する。

```text
MANOSUBE_REPOSITORY
= OS source, contracts, schemas, engines, tests

BOUND_PROJECT/.manosube/
= project civilization state
```

Runtime dataをrepository source directoryへ直接蓄積することはtarget architectureではない。

---

# 3. Accepted main — root as-built tree

```text
manosube-agent-civilization-os/
├── .gitignore
├── 00_KERNEL/
├── 01_SCHEMA/
├── 02_ENGINE/
├── 03_BINDING/
├── 04_BOOT/
├── 05_CLI/
├── 07_AGENT_RUNTIME/
├── docs/
├── examples/
├── scripts/
├── src/
├── tests/
├── LICENSE
├── NOTICE.md
├── ORIGIN.md
├── README.md
├── SECURITY.md
└── pyproject.toml
```

Root番号はPhase番号そのものではなく、repository上の責務配置である。番号の欠番、同名でない配置、または将来rootが未作成であることだけから、Phase failureを推論してはならない。

```text
ROOT_NUMBER
≠ PHASE_NUMBER

DIRECTORY_SEQUENCE
≠ ROADMAP_SEQUENCE
```

---

# 4. As-built responsibility map

| Root | Observed responsibility | Status |
|---|---|---|
| `00_KERNEL/` | Canonical contracts、Constitution、Invariants、Completion semantics、Vertical Proof | Implemented documentation surface |
| `01_SCHEMA/` | Canonical JSON schemas and schema policy | Implemented |
| `02_ENGINE/` | Historical/scaffold engine directories; most contain `.gitkeep` | Present scaffold, not implementation owner |
| `03_BINDING/` | Binding contracts、policy、template and trust boundary | Implemented contract surface |
| `04_BOOT/` | Boot contract and index | Implemented contract surface |
| `05_CLI/` | CLI contract and index | Implemented contract surface |
| `07_AGENT_RUNTIME/` | Temporary Agent lifecycle contract and index | Implemented contract surface |
| `docs/decisions/` | ADR lineage | Implemented decision record surface |
| `examples/01_minimal_kernel_cycle/` | Minimal project / vertical demonstration material | Implemented example surface |
| `scripts/` | Repository validators and verification helpers | Implemented support surface |
| `src/manosube_agent_civilization/` | Executable Python owners | Implemented through accepted Phase 12 |
| `tests/` | Contract、unit、integration、natural-cycle proofs | Implemented verification surface |

## 4.1 Important placement interpretation

`02_ENGINE/` is not the executable engine owner on accepted main. Executable implementation resides under `src/manosube_agent_civilization/`.

```text
02_ENGINE_DIRECTORY_PRESENT=true
02_ENGINE_EXECUTABLE_OWNER=false
PYTHON_EXECUTABLE_OWNER=src/manosube_agent_civilization
CLASSIFICATION=RATIFIED_EQUIVALENT_PLACEMENT
```

The scaffold must not be mistaken for a second engine or parallel owner.

---

# 5. Kernel as-built architecture

```text
00_KERNEL/
├── 01_OBJECTIVE/
├── 02_STATE/
├── 03_OBSERVATION/
├── 04_DIFFERENCE/
├── 05_AUTHORITY/
├── 06_CHANGE/
├── 07_EVIDENCE/
├── 08_REFLOW/
├── KERNEL_CONSTITUTION.md
├── KERNEL_INDEX.md
├── KERNEL_INVARIANTS.md
├── COMPLETION_SEMANTICS.md
├── HUMAN_AGENT_WORK_COMMUNICATION.md
├── KERNEL_VERTICAL_WORK_UNIT_DELIVERY.md
└── VERTICAL_PROOF_CONTRACT.md
```

Kernelの因果順序は保持されている。

```text
OBJECTIVE
→ STATE
→ OBSERVATION
→ DIFFERENCE
→ AUTHORITY
→ CHANGE
→ EVIDENCE
→ REFLOW
→ STATE
```

`09_LINEAGE/`という独立rootはaccepted mainに存在しない。LineageはState、Difference、ReflowおよびStoreのcontract/schema/implementationへ分散せず、各owner間の正規参照として実装されている。

```text
DEDICATED_LINEAGE_DIRECTORY_PRESENT=false
LINEAGE_CAPABILITY_ABSENT=false
CLASSIFICATION=RATIFIED_EQUIVALENT_PLACEMENT
```

---

# 6. Schema as-built architecture

```text
01_SCHEMA/
├── common/
├── objective/
├── state/
├── observation/
├── difference/
├── authority/
├── change/
├── evidence/
├── reflow/
├── binding/
├── SCHEMA_INDEX.md
├── MIGRATION_POLICY.md
└── VERSIONING_POLICY.md
```

Schemaは実装とは別責務だが、Canonical meaning、identity、fingerprint、Authority、Evidence sufficiency、Lineageまたはreconstructionへ影響する変更は、単なるdirectory changeではない。

```text
SCHEMA_CHANGE_MAY_REQUIRE_HUMAN_DECISION=true
SCHEMA_DIRECTORY_IS_NOT_CANONICAL_STATE_STORE=true
```

---

# 7. Executable package as-built architecture

```text
src/manosube_agent_civilization/
├── state/
├── observation/
├── difference/
├── authority/
├── change/
├── evidence/
├── reflow/
├── store/
├── binding/
├── boot/
├── cli/
├── agent_runtime/
├── development_binding/
├── topology.py
├── __init__.py
└── py.typed
```

## 7.1 Package ownership

| Package | Primary responsibility |
|---|---|
| `state` | Canonicalization and fingerprint |
| `observation` | Boundary、scope、source snapshot、normalization and observation |
| `difference` | Difference identity、derivation、lifecycle、completion and closure policy evaluation |
| `authority` | Rules、approval、prohibition、scope and deterministic decision |
| `change` | Authorized Change identity and construction |
| `evidence` | Evidence identity、construction、levels and sufficiency。`natural_path`はIssue #128の自然経路述語。E4はRuntime handoffからの非公開経路でだけ導出し、Reflowでの作り直しは`_NaturalPathReproductions`で要求に結び付ける |
| `reflow` | Closure route、atomic transition composition、reopen and lineage |
| `store` | Sole persistent file-store interface and atomic write ownership |
| `binding` | Project admission、boundary、identity and canonical binding route |
| `boot` | Project、Authority and State restoration into verified Boot context |
| `cli` | Removable CLI projection |
| `agent_runtime` | Temporary Agent lifecycle only |
| `development_binding` | Current repository development-role and command policy evaluation |
| `topology.py` | Architectural topology validation surface |

## 7.2 Canonical owner boundary

```text
CANONICAL_STATE_OWNER_COUNT=1
PERSISTENCE_OWNER=store

DIFFERENCE_COMPLETION_OWNER=difference
AUTHORITY_DECISION_OWNER=authority
EVIDENCE_SUFFICIENCY_OWNER=evidence
STATE_TRANSITION_COMPOSITION_OWNER=reflow
```

Packages may compose existing owners but must not duplicate them.

---

# 8. Test architecture

```text
tests/
├── contract/
├── unit/
├── integration/
├── natural_cycle/
├── fixtures/
└── shared helper modules
```

| Test layer | Architectural purpose |
|---|---|
| `contract/` | Static contract、schema、token and public-surface conformance |
| `unit/` | Owner-local deterministic behavior and rejection proofs |
| `integration/` | Real predecessor-to-owner route connection |
| `natural_cycle/` | Full canonical cycle and reconstruction proof |
| `fixtures/` | Explicit bounded worlds and immutable test inputs |

```text
CONTRACT_TEST
≠ VERTICAL_PROOF

UNIT_TEST
≠ REAL_OWNER_CONNECTION

TEST_COUNT
≠ ARCHITECTURAL_COMPLETION
```

The architecture requires vertical progression over local input-space exhaustion. Tests may harden an owner, but only a current-route blocker or required Phase Gate may prevent progression.

---

# 9. Phase 13 in-flight overlay

PR #52 adds the following paths over accepted main:

```text
08_VERIFICATION/
├── VERIFICATION_CONTRACT.md
└── VERIFICATION_INDEX.md

src/manosube_agent_civilization/independent_verification/
├── __init__.py
├── errors.py
├── route.py
└── types.py

tests/contract/independent_verification/
└── test_independent_verification_static_conformance.py

tests/integration/independent_verification/
└── test_run_independent_verification.py
```

No removed paths and no modified blob paths were observed between accepted main and the current PR tree; existing parent directory tree objects naturally have changed tree SHAs.

```text
IN_FLIGHT_ADDED_PATH_COUNT=12
IN_FLIGHT_ADDED_DIRECTORY_COUNT=4
IN_FLIGHT_ADDED_BLOB_COUNT=8
IN_FLIGHT_REMOVED_PATH_COUNT=0
IN_FLIGHT_MODIFIED_BLOB_COUNT=0
```

This overlay is not yet accepted as-built architecture.

さらに、Round 2で採択された次のarchitecture connections are not proven at this head:

```text
CANONICAL_VERIFIER_SELECTION_AUTHORITY_BINDING
VERIFICATION_RESULT_TO_EXISTING_EVIDENCE_OWNER_HANDOFF
UNAVAILABLE_WITH_DISTINGUISHABLE_PROVENANCE
```

Classification:

```text
CURRENT_PHASE_13_OVERLAY=IN_FLIGHT_NOT_ACCEPTED
ROUND_2_CONNECTION_GAPS=CURRENT_ROUTE_BLOCKER
```

---

# 10. Target responsibility architecture

Target architectureは、特定の未来directory名ではなく、交換不可能な責務と交換可能な器官の境界として固定する。

```text
Governance and Human meaning
        ↓
Policy and Constitution
        ↓
Canonical Kernel owners
        ↓
Binding and Runtime composition
        ↓
Temporary capability
        ↓
Adapters and Projections
        ↓
External World
```

Code dependencyは、外側から内側へ向かう。

```text
ADAPTER → KERNEL CONTRACT
INTERFACE → BOOT / KERNEL ROUTE
AGENT RUNTIME → VERIFIED BOOT CONTEXT
PROJECTION → CANONICAL IDENTITY
```

次は禁止する。

```text
KERNEL → GITHUB ADAPTER
KERNEL → MODEL PROVIDER
KERNEL → CLI
KERNEL → VPS
KERNEL → WEB UI
KERNEL → AGENT MEMORY
```

---

# 11. Target capability placement by roadmap

Future targetはPhase orderに従い、Phase開始前にdirectoryを先回りしてCanonical化しない。

| Phase | Target responsibility | Current architecture state |
|---:|---|---|
| 13 | Independent Verification adapter into existing Evidence owner | In-flight at PR #52; not accepted |
| 14 | GitHub observation/projection adapter | Absent by design |
| 15 | Runtime observation adapter | Absent by design |
| 16 | Replaceable model adapters | Absent by design |
| 17 | Read-only URL boot interface | Absent by design |
| 18 | Controlled autonomous Change execution | Absent by design |
| 19 | Dynamic multi-Agent execution | Absent by design |
| 20 | Long-running proof harness and metrics | Absent by design |
| 21 | Comparative benchmark harness | Absent by design |
| 22 | v1.0 acceptance and release surface | Absent by design |

```text
ABSENT_FUTURE_ADAPTER
≠ CURRENT_DEFECT

PREMATURE_DIRECTORY_CREATION
≠ PROGRESS
```

Exact directory names and numeric prefixes for Phase 14 onward require the bounded design work of the relevant Phase. This document must not pre-authorize them.

---

# 12. Target external-organ architecture

The following responsibilities remain replaceable organs:

| Organ | May do | May not own |
|---|---|---|
| Local repository observer | Observe bounded repository facts | Authority or completion |
| GitHub adapter | Project canonical records to Issues/PRs/checks and observe GitHub | Canonical identity or State |
| Runtime adapter | Observe bounded deployed/runtime reality | Repository-derived runtime truth |
| Natural path handoff（Issue #128 stage 2b） | `runtime/natural_path_handoff.py`がStoreとBootから、判定時点（NEW：現行かつ観測時点で有効、REPRODUCE：観測時点で有効）を確定し、`evidence_handoff`と同じ準備をしたうえで、Evidenceの非公開経路`_derive_natural_path_evidence`へ渡す。E4を決めるのはEvidenceだけである | 汎用入口からのE4、呼び出し側が選んだ鍵 |
| Natural path reproduction in Reflow（Issue #128 stage 2c） | `reflow.route.reflow`だけが、自然経路の要求をhandoffのREPRODUCEで作り直し、要求に結び付けた`_NaturalPathReproductions`を内部の評価経路と`_commit_reproduced_reflow`へ渡す。公開の評価・解決・コミットは保留または拒否する | 公開の要求の欄や引数から渡されるE4、公開の`commit_reflow`によるE4の確定 |
| Natural path declaration（Issue #128 stage 2a） | Humanが署名した、起動主体と実行主体の組（各配備宣言の正確な世代、署名鍵、鍵の運用前提、鮮度）を、`runtime/natural_path_declaration.py`の単調な連鎖で登録する。時刻tに有効だった世代は、Humanの署名が覆う時刻と連鎖の順序だけで決める | Store の`committed_at`からの推定、呼び出し側が渡す鍵 |
| Model adapter | Invoke a selected model within explicit input/authority | State、Authority、Evidence sufficiency |
| CLI | Present and invoke existing routes | Kernel semantics |
| URL read-only boot | Restore and project under read-only Authority | Change permission |
| Human projection | Render status and request decisions | Silent Human adoption |

No adapter outage may destroy Canonical State.

---

# 13. Target bound-project state tree

Conceptual target:

```text
bound-project/
└── .manosube/
    ├── BINDING.json
    ├── OBJECTIVE.json
    ├── BOUNDARY.json
    ├── AUTHORITY.json
    ├── STATE/
    ├── DIFFERENCE/
    ├── CHANGE/
    ├── EVIDENCE/
    ├── LINEAGE/
    └── RUNTIME/
```

This is a responsibility projection, not a requirement that the FileStateStore expose this exact physical directory arrangement. Physical persistence may use manifests、content-addressed records and atomic transaction structures, provided:

```text
CANONICAL_STATE_OWNER_COUNT=1
STATE_RELOADABLE=true
LINEAGE_RECONSTRUCTABLE=true
ATOMIC_VISIBILITY=true
RECOVERY_FAILS_CLOSED=true
ADAPTER_CANNOT_WRITE_DIRECTLY=true
```

Therefore the conceptual tree and physical Store layout may differ without contradiction.

---

# 14. As-built to target classification

| Observed difference | Classification | Reason |
|---|---|---|
| Executable code is under `src/`, not `02_ENGINE/` | `RATIFIED_EQUIVALENT_PLACEMENT` | Standard Python package is the sole executable owner |
| No dedicated `09_LINEAGE/` root | `RATIFIED_EQUIVALENT_PLACEMENT` | Lineage is owned across State/Reflow/Store contracts and records |
| No top-level `WORLD/` package | `RATIFIED_EQUIVALENT_PLACEMENT` | Repository world enters through Observation and Binding boundaries |
| Phase 12 lacks real Agent execution | `DEFERRED_REMAINING_DIFFERENCE` | Lifecycle complete; execution contract explicitly deferred |
| Phase 13 paths exist only in PR #52 | `CURRENT_ROUTE_BLOCKER` until accepted | Open PR cannot become accepted architecture by existence |
| Phase 14+ adapter roots are absent | `DEFERRED_REMAINING_DIFFERENCE` by roadmap | Not yet authorized implementation scope |
| Old proposed names differ from current names | `HISTORICAL_NAME_ONLY` | Responsibility and owner identity govern, not historical spelling |

No `UNRESOLVED_STRUCTURAL_CONTRADICTION` is declared in accepted main by this observation.

```text
UNRESOLVED_STRUCTURAL_CONTRADICTION_COUNT=0
```

This non-claim does not clear Phase 13 blockers recorded in `03_CURRENT_DEVELOPMENT_STATE.md`.

---

# 15. Architecture invariants

```text
KERNEL_HAS_NO_MODEL_DEPENDENCY
KERNEL_HAS_NO_GITHUB_DEPENDENCY
KERNEL_HAS_NO_VPS_DEPENDENCY
KERNEL_HAS_NO_CLI_DEPENDENCY
KERNEL_HAS_NO_WEB_UI_DEPENDENCY

AGENT_IS_NOT_STATE
ISSUE_IS_NOT_DIFFERENCE
PR_IS_NOT_CHANGE_AUTHORITY
CI_PASS_IS_NOT_COMPLETION
MEMORY_IS_NOT_CANONICAL_TRUTH

EVERY_CHANGE_HAS_AUTHORITY
EVERY_CLOSURE_HAS_SUFFICIENT_EVIDENCE
EVERY_COMPLETION_REQUIRES_REOBSERVATION
EVERY_STATE_TRANSITION_HAS_LINEAGE
```

Architecture tests should guard forbidden dependencies and duplicate owners. They must not freeze harmless filenames or prevent ratified equivalent placement.

---

# 16. Import and ownership rules

## 16.1 Allowed direction

```text
outer adapter or interface
→ public Kernel / Boot / Binding contract
→ deterministic owner
→ sole Store interface
```

## 16.2 Forbidden direction

```text
kernel imports provider-specific model
kernel imports GitHub client
kernel imports VPS/runtime provider
kernel imports CLI renderer
adapter mutates Store internals
agent creates Authority
projection closes Difference
verifier persists its own Evidence
second component creates parallel State registry
```

## 16.3 Composition rule

Cross-owner orchestration must pass canonical references and typed values. It must not infer identity from cwd、environment、conversation、branch name、Issue number or provider metadata.

---

# 17. Architecture change control

The following changes require explicit Human approval:

```text
KERNEL_BOUNDARY_CHANGE
CANONICAL_OWNER_CHANGE
DEPENDENCY_DIRECTION_CHANGE
AUTHORITY_OWNER_CHANGE
COMPLETION_OWNER_CHANGE
STORE_OWNER_CHANGE
TARGET_RESPONSIBILITY_CHANGE
PHASE_TO_ARCHITECTURE_MAPPING_CHANGE
```

The following may be implementation-level changes when semantics remain unchanged:

```text
internal module split
private helper relocation
test file reorganization
ratified equivalent placement
non-semantic filename correction
```

An Agent、PR or existing directory cannot ratify its own architectural expansion.

---

# 18. Update procedure

This file must be updated when:

```text
accepted main tree materially changes
new Phase architecture is merged and re-observed
package ownership changes
canonical dependency direction changes
target responsibility changes by Human Decision
an equivalent placement is newly ratified
an unresolved structural contradiction is found or closed
```

Each update must record:

```text
OBSERVED_AT_UTC
AS_BUILT_REF
recursive tree completeness
material added / removed / moved owners
classification of every as-built / target difference
Human decision when target architecture changes
```

---

# 19. Architecture receipt

```text
OBSERVED_AT_UTC=2026-09-07T10:42:45Z
AS_BUILT_REF=1d41f7d1e79441249382be07e8d8dbed618331c8
AS_BUILT_TREE_ENTRY_COUNT=547
AS_BUILT_BLOB_COUNT=443
AS_BUILT_DIRECTORY_COUNT=104
AS_BUILT_TREE_TRUNCATED=false

IN_FLIGHT_REF=46975506299ada4cc5708b559d7de734cb05236f
IN_FLIGHT_TREE_ENTRY_COUNT=528
IN_FLIGHT_BLOB_COUNT=424
IN_FLIGHT_DIRECTORY_COUNT=104
IN_FLIGHT_TREE_TRUNCATED=false

EXECUTABLE_OWNER_ROOT=src/manosube_agent_civilization
CANONICAL_STATE_OWNER_COUNT=1
KERNEL_DEPENDENCY_ON_EXTERNAL_ADAPTERS=false

PHASE_13_OVERLAY_ACCEPTED=false
PHASE_14_PLUS_IMPLEMENTED=false
TEMPORARY_AGENT_EXECUTION_CONTRACT=DEFERRED_REMAINING_DIFFERENCE
UNRESOLVED_STRUCTURAL_CONTRADICTION_COUNT=0
```

This receipt proves only the observed architecture of the specified refs and the stated target mapping. It does not prove Phase acceptance, runtime behavior, test success, or Objective completion.

---

# 20. Accepted architecture through Phase 16

```text
OBSERVED_AT_UTC=2026-09-10T05:53:55Z
AS_BUILT_REF=8bc9d0e7a3784b658f8b523361904552f089b3c6
AS_BUILT_TREE_ENTRY_COUNT=684
AS_BUILT_BLOB_COUNT=558
AS_BUILT_DIRECTORY_COUNT=126
AS_BUILT_TREE_TRUNCATED=false

ACCEPTED_PHASE_RANGE=0..16
PHASE_13_INDEPENDENT_VERIFICATION_ACCEPTED=true
PHASE_14_GITHUB_PROJECTION_ACCEPTED=true
PHASE_15_RUNTIME_ACCEPTED=true
PHASE_16_MODEL_RUNTIME_ACCEPTED=true
PHASE_17_IMPLEMENTED=false
```

Phase 16で追加されたas-built ownerは `11_MODEL_RUNTIME/`、
`src/manosube_agent_civilization/model_runtime/`、7件のModel Runtime/Authority schema、および既存
Authority/Evidence ownerへの限定拡張である。`07_AGENT_RUNTIME/` と
`src/manosube_agent_civilization/agent_runtime/` はPhase 12のTemporary Agent Execution Contractを
引き続き所有し、Phase 16は第二のexecution-contract ownerを作らない。

```text
TEMPORARY_AGENT_EXECUTION_CONTRACT_OWNER=PHASE_12_TEMPORARY_AGENT
MODEL_RUNTIME_ROLE=CONSUMER_AND_PROVIDER_NEUTRAL_ADAPTER_BINDING
SECOND_EXECUTION_CONTRACT=false
MODEL_OUTPUT_IS_AUTHORITY=false
MODEL_OUTPUT_IS_EVIDENCE=false
LIVE_PROVIDER_CREDENTIAL_USE=false
AUTONOMOUS_CHANGE=false
CANONICAL_STATE_OWNER_COUNT=1
```

Phase 13からPhase 16までに追加されたIndependent Verification、GitHub Projection、Runtime、Model
Runtimeは、State、Observation、Difference、Authority、Change、Evidence、Reflow、Binding、Bootの
既存ownerを置換しない。各adapterは外部境界であり、Kernelの正準StateまたはHuman Authorityには
ならない。

---

# 21. Accepted architecture through Phase 17

```text
OBSERVED_AT_UTC=2026-09-10T14:17:21Z
AS_BUILT_REF=faed2e0fc8caa4977cf831f67d2fe0c6d2976427
AS_BUILT_TREE_ENTRY_COUNT=713
AS_BUILT_BLOB_COUNT=581
AS_BUILT_DIRECTORY_COUNT=132
AS_BUILT_TREE_TRUNCATED=false

ACCEPTED_PHASE_RANGE=0..17
PHASE_17_URL_BOOT_ACCEPTED=true
PHASE_18_AUTONOMOUS_CHANGE_IMPLEMENTED=false
```

Phase 17で追加されたas-built surfaceは、`12_URL_BOOT/`、
`src/manosube_agent_civilization/url_boot/`、
`01_SCHEMA/url_boot/url_source_observation_envelope.schema.json`、および既存source-impact mappingへの
限定的な登録である。URL Bootは独立Kernel、browser agent、crawler、一般HTTP clientまたは
Change executorではない。

```text
URL_BOOT_ROLE=BOUNDED_READ_ONLY_EXTERNAL_OBSERVATION_ADAPTER
URL_CONTENT_IS_AUTHORITY=false
URL_CONTENT_CAN_MUTATE_STATE=false
URL_CONTENT_CAN_EXECUTE_CHANGE=false
REDIRECT_REAUTHORIZED_EACH_HOP=true
NETWORK_ADMISSION_ROUTE_OWNED=true
FAILED_OR_REFUSED_FETCH_COMMITS_STATE=false
EXACT_BINDING_BOOT_PROVENANCE_REQUIRED=true
SEPARATE_URL_KERNEL=false
SECOND_OBSERVATION_OWNER=false
SECOND_EVIDENCE_OWNER=false
SECOND_AUTHORITY_OWNER=false
CANONICAL_STATE_OWNER_COUNT=1
PARALLEL_CANONICAL_AUTHORITY=0
AUTONOMOUS_CHANGE=false
```

production compositionはcaller-supplied adapter objectまたはclassifier/resolver/connector callableを
保持しない。adapter identityはcomposition時にexact built-in plain dataとして一度だけ検証・
再構築・freezeされ、production routeのDNS解決、address分類および接続はfixed shipped pathが所有する。
loopbackを許すdisposable local verticalは非出荷test fixtureに隔離され、issuerとverifierはEd25519で
分離される。これらはPhase 17のread-only observation Boundaryを成立させるが、Phase 18の
Autonomous Change権限または実装を先取りしない。

---

# 22. Accepted architecture through Phase 18

```text
OBSERVED_AT_UTC=2026-09-11T09:47:55Z
AS_BUILT_REF=91128e332138bb23466bf0f43a9f633cd646e891
AS_BUILT_TREE_ENTRY_COUNT=749
AS_BUILT_BLOB_COUNT=611
AS_BUILT_DIRECTORY_COUNT=138
AS_BUILT_TREE_TRUNCATED=false

ACCEPTED_PHASE_RANGE=0..18
PHASE_18_CONTROLLED_AUTONOMOUS_CHANGE_ACCEPTED=true
PHASE_19_MULTI_AGENT_IMPLEMENTED=false
```

Phase 18で追加されたas-built surfaceは、`13_CHANGE_EXECUTOR/`、
`src/manosube_agent_civilization/change_executor/`、
`01_SCHEMA/change_executor/`の5 schema、および既存static/source-impact mappingへの限定的な登録である。
Change Executorは既にAuthority確認済みのcanonical Changeを、composition時に固定・検証されたclosed
Boundaryとadapter identityの下で実行するadapter layerであり、Kernel elementではない。

```text
CHANGE_EXECUTOR_ROLE=BOUNDED_AUTHORIZED_CHANGE_EXECUTION_ADAPTER
CHANGE_EXECUTOR_OWNER_COUNT=1
AUTONOMY_BOUNDARY_EXPLICIT=true
AUTHORITY_CHECK_BEFORE_EXECUTION=true
PROHIBITED_SCOPE_BLOCKED=true
STALE_AUTHORITY_BLOCKED=true
EXECUTION_IDEMPOTENCY_DEFINED=true
AGENT_CANNOT_SELF_CLOSE=true
REOBSERVATION_REQUIRED=true
HUMAN_KILL_SWITCH_PROVEN=true
SECOND_STATE_OWNER=false
SECOND_OBSERVATION_OWNER=false
SECOND_EVIDENCE_OWNER=false
SECOND_AUTHORITY_OWNER=false
SECOND_REFLOW_OWNER=false
CANONICAL_STATE_OWNER_COUNT=1
PARALLEL_CANONICAL_AUTHORITY=0
```

production adapterはcaller-supplied disposable worktreeに限定されたfilesystem write/deleteだけを扱い、
GitHub push/merge、deployment、credential、billing、security policy、Objective、Authority、Kernel
Constitution、completion semantics、任意shell/subprocess/networkまたはproduction mutationを許可しない。
intent、attempt、terminal receiptおよびkill-switch chainはChange Executor固有のexecution記録であり、
既存canonical State、Observation、EvidenceまたはReflow ownerを置換しない。

Phase 19のdynamic multi-agent selection、Agent-specific provenance、conflict representation、Evidence
aggregation inputおよびrelease receiptは、このaccepted architectureには未実装である。

---

# 23. Accepted architecture through Phase 19

```text
OBSERVED_AT_UTC=2026-09-13T13:29:29Z
AS_BUILT_REF=a73d6e804e8ae40491d3aeded989c997b68c93f0
AS_BUILT_TREE_ENTRY_COUNT=782
AS_BUILT_BLOB_COUNT=638
AS_BUILT_DIRECTORY_COUNT=144
AS_BUILT_TREE_TRUNCATED=false

ACCEPTED_PHASE_RANGE=0..19
PHASE_19_MULTI_AGENT_DYNAMIC_EXECUTION_ACCEPTED=true
PHASE_20_IMPLEMENTED=false
```

Phase 19で追加されたas-built surfaceは、`14_MULTI_AGENT/`(`MULTI_AGENT_CONTRACT.md`・
`MULTI_AGENT_INDEX.md`)、`src/manosube_agent_civilization/multi_agent/`(`__init__.py`・
`engine.py`・`errors.py`・`evidence_handoff.py`・`identity.py`・`route.py`・`selection.py`・
`types.py`の8ファイル)、`01_SCHEMA/multi_agent/`の7 schema(schema count 72→79)、
`tests/unit/multi_agent/`・`tests/contract/multi_agent/`・`tests/integration/multi_agent/`
(固定fixture `tests/fixtures/multi_agent_world.py`を含む9テストファイル)、既存
`src/manosube_agent_civilization/model_runtime/route.py`への12回のStructural Review
(Round 1〜12)を通じた限定的な追加公開wrapper群(`resolve_and_verify_committed_work_unit`・
`resolve_and_verify_committed_authority_decision`ほか)、および新設
`src/manosube_agent_civilization/model_runtime/claim_identity.py`である。この最後のモジュールは
単なるroute wrapperではなく、Structural Review Round 6(P19-R6-F2)がPhase 19の
`multi_agent_slot_attempt_envelope_claim`記録種別のidentity・semantic fingerprint・schemaの
唯一のownerとして`multi_agent`から`model_runtime`側へ再配置し、Round 7(P19-R7-F1)が同じ
ownerに`multi_agent_dynamic_execution_plan`記録種別のidentity・semantic fingerprint・schemaも
拡張した、Phase 19 plan/claim identity検証の単一責任owner(model_runtimeは`multi_agent`を
importしないという既存境界を保ったまま、caller供給のclaim/plan本体をこのmoduleで独立に
再計算・検証する)である。Multi-Agent orchestrationは独立Kernelではなく、Phase 12 Temporary
Agent lifecycle・Difference/Authority/Change/Evidence/Reflowの既存canonical ownerを再利用する
薄いorchestration layerである。

```text
MULTI_AGENT_ROLE=BOUNDED_DIFFERENCE_DRIVEN_TEMPORARY_AGENT_ORCHESTRATION_ADAPTER
MULTI_AGENT_OWNER_COUNT=1
MAX_AGENT_SLOTS=3
AUTHORITY_MINTING_CALL_COUNT=0
CHANGE_EXECUTOR_REACHABLE_CAPABILITY_COUNT=0
CONFLICT_SILENT_COLLAPSE=false
EVIDENCE_SUFFICIENCY_DECLARED_BY_THIS_PACKAGE=false
DIFFERENCE_CLOSURE_DECLARED_BY_THIS_PACKAGE=false
RELEASE_RECEIPT_REQUIRED_BEFORE_AGGREGATION=true
NARROW_NATURAL_KEY_IDENTITY_FOR_FIVE_OF_SIX_RECORD_KINDS=true
SECOND_STATE_OWNER=false
SECOND_OBSERVATION_OWNER=false
SECOND_EVIDENCE_OWNER=false
SECOND_AUTHORITY_OWNER=false
SECOND_REFLOW_OWNER=false
SECOND_AGENT_LIFECYCLE_OWNER=false
CANONICAL_STATE_OWNER_COUNT=1
PARALLEL_CANONICAL_AUTHORITY=0
```

production route.pyは`start_temporary_agent`呼び出しを厳密に2箇所(いずれも`try/finally`で
release)しか持たず、システム全体で唯一のcapability(`PROPOSE_EVIDENCE_CANDIDATE`、read-only)は
`change_executor`に到達しない。Structural Review Round 1〜12は、canonical Work Unit/Authority
Decision/Envelope lineageの推移的証明の隙間、attempt identity、Project Binding/Human Authority
continuity、adapter/request identity continuityを段階的に閉じ、Round 12でReplay経路だけでなく
実際の公開Evidence hand-off route(`route_orchestration_to_evidence`)自身がRound 11の偽造class
双方を拒否することを直接証明した。この時点で構造上のfindingは0件である。

Phase 20は、このaccepted architectureにはまだ実装されていない。Phase 20実装には、別件の
governance/kernel Difference(Issue #80、`FD-0004`、acceptance policy lineageと未宣言gate拒否)の
kernel実装完了・受入が前提条件として必要であり、加えて専用Issue上のObjective / Boundary /
AuthorityへのSHUKOUの明示採択が別途必要である。

---

# 24. Accepted architecture through FD-0004 (Issue #80)

```text
OBSERVED_AT_UTC=2026-09-14T05:45:38Z
AS_BUILT_REF=fca6b1646bb178e945f5eaad4725bc6a3a63bf8e
AS_BUILT_TREE_ENTRY_COUNT=810
AS_BUILT_BLOB_COUNT=660
AS_BUILT_DIRECTORY_COUNT=150
AS_BUILT_TREE_TRUNCATED=false

ACCEPTED_PHASE_RANGE=0..19
FD_0004_ACCEPTANCE_POLICY_LINEAGE_ACCEPTED=true
GOVERNING_ISSUE=#80
MERGED_PR=#82
PHASE_20_IMPLEMENTED=false
```

Issue #80(`FD-0004`)は、新規roadmap Phaseではなく、Phase 19完成後に発見された
governance/kernelのDifference(Phase 19自身のAcceptance Authority/Required Evidence混同drift
incidentへの恒久的な保護機構)であり、Phase 20実装の前提条件として別途accepted された。

追加されたas-built surfaceは、`15_ACCEPTANCE_POLICY/`(`ACCEPTANCE_POLICY_CONTRACT.md`・
`ACCEPTANCE_POLICY_INDEX.md`)、`01_SCHEMA/acceptance_policy/`の7 schema(schema count
79→86)、`src/manosube_agent_civilization/acceptance_policy/`(`__init__.py`・`engine.py`・
`errors.py`・`identity.py`・`route.py`・`types.py`・`validation.py`の7ファイル)、
`tests/unit/acceptance_policy/`・`tests/contract/acceptance_policy/`・
`tests/integration/acceptance_policy/`(固定fixture`tests/fixtures/acceptance_policy_world.py`
を含む複数テストファイル、delivery head時点で120 targeted tests)である。

Acceptance Policy Lineageは独立Kernel要素ではなく(`KERNEL_ELEMENT_COUNT=8`は不変)、
既存のStore commit経路(`store.commit.commit_state_transition`、`SINGLE_COMMITTER_REQUIRED`)
と`development_binding.adoption_record`(Human Authority `SHUKOU`との値比較、importなし)の
みを再利用するadapter/lineage layerである。`authority`・`evidence`・`reflow`・`difference`・
`change_executor`のいずれもimportしない。4回のStructural Review(Round 1〜4)は、canonical
genesis Project Binding trust root証明の欠落、Human-Authority署名payloadの部分性、adoption
読取時のtarget再検証欠落、caller-owned入力のdetachタイミングを段階的に閉じ、Round 4で構造上の
findingは0件となった。

```text
ACCEPTANCE_POLICY_ROLE=ACCEPTANCE_POLICY_LINEAGE_AND_UNDECLARED_GATE_REJECTION_ADAPTER
ACCEPTANCE_POLICY_OWNER_COUNT=1
PUBLIC_ACCEPTANCE_POLICY_ENTRY_POINT_COUNT=9
STRUCTURAL_REVIEW_ROUNDS_APPLIED=4
STRUCTURAL_REVIEW_FINDINGS_OPEN=0
SECOND_STATE_OWNER=false
SECOND_AUTHORITY_OWNER=false
SECOND_EVIDENCE_OWNER=false
SECOND_REFLOW_OWNER=false
SECOND_HUMAN_AUTHORITY_OWNER=false
PARALLEL_CANONICAL_AUTHORITY=0
CANONICAL_STATE_OWNER_COUNT=1
```

Phase 20は、このaccepted architectureにはまだ実装されていない。Phase 20実装には、Phase 20
専用Issue上のObjective / Boundary / AuthorityへのSHUKOUの明示採択が別途必要である。

---

# 25. Accepted architecture through PR #84 (Issue #22 — Human Wait-Time Transparency vertical)

```text
OBSERVED_AT_UTC=2026-09-15
AS_BUILT_REF=786036a818d7446429b95d98ed46e6e28bed7b6e
AS_BUILT_TREE_ENTRY_COUNT=838
AS_BUILT_BLOB_COUNT=682
AS_BUILT_DIRECTORY_COUNT=156
AS_BUILT_TREE_TRUNCATED=false

GOVERNING_ISSUE=#22
MERGED_PR=#84
PHASE_20_IMPLEMENTED=false
```

Issue #22(Human Wait-Time Transparency contract)は、新規roadmap Phaseではなく、
Human／Agent間のcross-cutting coordination semanticsを扱う専用work unitとして、
PR #84によりkernelへ統合された。

追加されたas-built surfaceは、3件の closed Work-Time Transparency schema(`01_SCHEMA/
work_time_transparency/`: `work_time_coordination_open`・`work_time_coordination_update`・
`work_time_coordination_terminal`、schema count 86→89)、新package
`src/manosube_agent_civilization/work_time_transparency/`(narrow-key識別方式と単一の
composition primitive `with_work_time_coordination`)、Store所有のProject-State-orthogonal
append-only coordination ledger(`coordination/ledger.jsonl`)、および7つの必須adapter
(CLI・Temporary Agent・Model Runtime・Multi-Agent・Change Executor・Independent
Verification・GitHub Projection)全経路への統合である。

```text
WORK_TIME_TRANSPARENCY_ROLE=CROSS_CUTTING_HUMAN_AGENT_COORDINATION_SEMANTICS_ADAPTER
COORDINATION_LEDGER_OWNER=STORE
COORDINATION_LEDGER_PROJECT_STATE_ORTHOGONAL=true
MANDATORY_REAL_ADAPTER_INTEGRATION_COUNT=7
BOOT_READ_ONLY_AND_RECURSION_FREE_EXCLUSION=true
RESOLVE_AND_VERIFY_LINEAGE_BOUNDARY=true
ATOMIC_TIP_GUARD_AND_DUPLICATE_FACT_REFUSAL=true
SEVEN_STAGE_CRASH_RECOVERY_FAULT_MATRIX=true
EXACT_OUTER_WORK_UNIT_JOIN_BINDING=true
STRUCTURAL_REVIEW_ROUNDS_APPLIED=5
STRUCTURAL_REVIEW_FINDINGS_OPEN=0
SECOND_STATE_OWNER=false
SECOND_AUTHORITY_OWNER=false
SECOND_EVIDENCE_OWNER=false
SECOND_REFLOW_OWNER=false
SECOND_HUMAN_AUTHORITY_OWNER=false
PARALLEL_CANONICAL_AUTHORITY=0
CANONICAL_STATE_OWNER_COUNT=1
```

exact outer work-unit join binding(Round 5、`P84-R5-F1`)は、`multi_agent.route.
open_dynamic_execution_plan`が自身のnested `model_runtime`呼び出しへ渡すjoined coordination
reporterを、自身が実際に開いたoutermost work unitの正確な識別子と一致することを要求し、
同一Store/project/bindingで同時に生存する別のMULTI_AGENT coordinationからの生きた
reporterの取り違えを拒否する。

Phase 20は、このaccepted architectureにはまだ実装されていない。Phase 20実装には、Phase 20
専用Issue上のObjective / Boundary / AuthorityへのSHUKOUの明示採択が別途必要である。

# 26. Accepted architecture through PR #87 (Phase 20 — Long-running Project Proof)

```text
OBSERVED_AT_UTC=2026-09-16T04:19:18Z
AS_BUILT_REF=23c1861163369fa5e12685677eca8f0a2dfafabf
AS_BUILT_TREE_ENTRY_COUNT=854
AS_BUILT_BLOB_COUNT=703
AS_BUILT_DIRECTORY_COUNT=151
AS_BUILT_TREE_TRUNCATED=false

GOVERNING_ISSUE=#86
MERGED_PR=#87
PHASE_20_IMPLEMENTED=true
PHASE_21_IMPLEMENTED=false
```

Phase 20(Long-running Project Proof、Issue #86)は、既存の自然routeのみを通じて、長期間に
わたる多数の連続Structural Difference処理(T10/T30/T50/T100、単一corpusの literal prefix)を、
Canonical State/LineageがReal process/session loss・繰り返しAgent/runtime-identity swap・
runtime reachability不確実性を実際に生存させることで証明する、PR #87によりkernelへ統合された
roadmap Phaseである。

追加されたas-built surfaceは、`00_KERNEL/LONG_RUNNING_PROOF_CONTRACT.md`(contract)、1件の
新規closed schema`01_SCHEMA/long_running_proof_artifact/long_running_proof_artifact_bundle.
schema.json`(schema count 89→90)、新package`src/manosube_agent_civilization/
long_running_proof_artifact/`(durable content-addressed artifact bundle -- `run_outcome`
`COMMITTED`/`FAILED`を含む -- をStore自身の直交的coordination ledger経由でのみ永続化し、
`commit_state_transition`へは一切到達しない)、および`tests/long_running_proof/`・
`tests/fixtures/long_running_proof.py`・`tests/contract/long_running_proof_artifact/`
(test-onlyのproof harnessとcontract suite)である。

```text
LONG_RUNNING_PROOF_ROLE=SEQUENTIAL_STRUCTURAL_DIFFERENCE_SCALE_PROOF_HARNESS
ARTIFACT_BUNDLE_LEDGER_OWNER=STORE
ARTIFACT_BUNDLE_PROJECT_STATE_ORTHOGONAL=true
GATE_20_ALL_FOUR_TIERS_PROVEN=true
REAL_PROCESS_BOUNDARY_SESSION_LOSS_RECOVERY=true
AGENT_SWAP_MINIMUM_PROVEN=true
RUNTIME_REACHABILITY_TOTALITY_PROVEN=true
REAL_ORCHESTRATED_ROUTE_REFUSAL_DURABLY_RECORDED=true
STRUCTURAL_REVIEW_ROUND_1_FINDINGS_CLOSED=9
STRUCTURAL_REVIEW_ROUND_2_FINDINGS_CLOSED=1
STRUCTURAL_REVIEW_FINDINGS_OPEN=0
SECOND_STATE_OWNER=false
SECOND_AUTHORITY_OWNER=false
SECOND_EVIDENCE_OWNER=false
SECOND_REFLOW_OWNER=false
SECOND_HUMAN_AUTHORITY_OWNER=false
PARALLEL_CANONICAL_AUTHORITY=0
CANONICAL_STATE_OWNER_COUNT=1
```

Phase 21は、このaccepted architectureにはまだ実装されていない。Issue #86のcloseとPhase 21
専用Issueの作成は、本節の記録元となったpost-merge source-sync PR自身がSHUKOUによりmergeされ、
resulting`main`がGitHub API経由で再観測された後にのみ許可される。Phase 21実装には、その専用
Issue上でのSHUKOUの別途明示的な採択が必要である。

# 27. Accepted architecture through PR #90 (Phase 21 — Comparative Benchmark)

```text
OBSERVED_AT_UTC=2026-09-18T13:52:24Z
AS_BUILT_REF=c850ee99fa9a16c0c982fa18a3c9264a7f1e1931
AS_BUILT_TREE_ENTRY_COUNT=953
AS_BUILT_BLOB_COUNT=780
AS_BUILT_DIRECTORY_COUNT=173
AS_BUILT_TREE_TRUNCATED=false

GOVERNING_ISSUE=#89
MERGED_PR=#90
PHASE_21_IMPLEMENTED=true
PHASE_22_IMPLEMENTED=false
```

Phase 21(Comparative Benchmark、Issue #89)は、同一Agent、同一frozen task corpus、同一
Boundaryのもとで、MANOSUBE有無による差を第三者が再現できる形で測定するroadmap Phaseであり、
PR #90によりkernelへ統合された。PR #90はSHUKOU(`manosube`)によりmerge commit
`c850ee99fa9a16c0c982fa18a3c9264a7f1e1931`としてmergeされ、live `main`は本節作成直前のGitHub
API独立readbackで同一SHAであることを確認済みである。merge commitのfirst parentはRound 1採択
base`f97ba6fa973ba07e7674690d158cc156a10da04a`、second parentはreviewed delivery head
`61478122630cbd0bd1c601431f072fa77cc47d7a`であり、両者のfile diffは0、treeは同一である。

追加されたas-built surfaceは、`00_KERNEL/COMPARATIVE_BENCHMARK_CONTRACT.md`(contract、
section 11a時点でP90-R7/P90-R8の是正を反映)、新package`src/manosube_agent_civilization/
comparative_benchmark/`(10 public entry pointsが`commit_/resolve_{protocol_freeze,
result_bundle,reproduction_receipt}`および独立reproduction submission/trust-anchor admission
routesを提供し、いずれもStore自身の直交的coordination ledger`commit_coordination_record_at_
tip`経由でのみ永続化され、`commit_state_transition`へは一切到達しない)、5件の新規closed
schema`01_SCHEMA/comparative_benchmark/`、frozen 8-task corpus fixture
`tests/fixtures/comparative_benchmark.py`とその real-Agent frozen-protocol派生
(`tests/fixtures/comparative_benchmark_frozen_protocol.py`、
`tests/fixtures/comparative_benchmark_rebind_protocol.py`)、および対応するorchestrator/
contract/negative-control test suite一式である。

```text
COMPARATIVE_BENCHMARK_ROLE=MANOSUBE_PRESENT_VS_ABSENT_COMPARATIVE_MEASUREMENT_HARNESS
COORDINATION_LEDGER_OWNER=STORE
BENCHMARK_STATE_TRANSITION_ORTHOGONAL=true
GATE_21_ALL_SEVEN_BOOLEANS_SATISFIED=true
GATE_21_SATISFACTION_BASIS=EXPLICIT_LAYERED_EVIDENCE_TWO_CORPORA_NEVER_CONFLATED
ORIGINAL_8_TASK_CORPUS_PROJECT_ID=PRJ-CB21-0001
FROZEN_PROTOCOL_REAL_AGENT_CORPUS_PROJECT_ID=PRJ-CB21-R6-0001
THIRD_PARTY_REPRODUCTION_RECEIPT_ADMITTED=true
EIGHT_ROADMAP_PROOF_DIMENSIONS_MEASUREMENT_STATUS=0_FULLY_2_PARTIALLY_6_NOT_MEASURED
UNKNOWN_NE_ZERO=true
STRUCTURAL_REVIEW_ROUNDS_TO_MERGE=8
STRUCTURAL_REVIEW_FINDINGS_OPEN_AT_MERGE=0
SECOND_STATE_OWNER=false
SECOND_AUTHORITY_OWNER=false
SECOND_EVIDENCE_OWNER=false
SECOND_REFLOW_OWNER=false
SECOND_HUMAN_AUTHORITY_OWNER=false
PARALLEL_CANONICAL_AUTHORITY=0
CANONICAL_STATE_OWNER_COUNT=1
```

Phase 21のGate 21全七booleanが受入済みであることは、8個のroadmap比較軸(Issue #89 §5)全ての
完全測定を意味しない -- `06_DEFERRED_DIFFERENCES.md`FD-0005が、この残る測定gap
(`0 FULLY / 2 PARTIALLY / 6 NOT_MEASURED`)をnon-blocking Deferred Differenceとして保持する
(`FD-0004`はIssue #80 Acceptance Policy Lineageの既存識別子であり、本節はそれと衝突しない)。
Phase 22は、このaccepted architectureにはまだ実装されていない。Issue #89のcloseとPhase 22の
着手は、本節の記録元となったpost-merge source-sync PR自身がSHUKOUによりmergeされ、resulting
`main`がGitHub API経由で再観測された後にのみ許可される。Phase 22実装には、その専用Issue上での
SHUKOUの別途明示的な採択が必要である。

# 28. Accepted architecture through v1.0.0 release and v1.0.1 surface-consistency source-sync (Issue #92, Issue #96)

Phase 22 (v1.0 Acceptance、Issue #92) はPR #93〜#95を通じて実装され、SHUKOUの最終Human
acceptanceを経てimmutable tag`v1.0.0`がaccepted-main commit
`f384e6acc01cd3d7a1992e931faba94e36f523a3`へ作成され、public GitHub Release
「MANOSUBE Agent Civilization OS v1.0.0」として公開された
(独立再確認は`03_CURRENT_DEVELOPMENT_STATE.md`§78を参照)。本節作成直前のGitHub API独立
readbackで、live `main`が同一SHAであること、tag`v1.0.0`が同一commitを指すこと、0 open PR
であることを確認済みである。`src/`パッケージ構成自体はPR #90 (§27) 以降変更されていない --
本節が記録するのはtag/release identity boundaryの確定と、それに続く`ADOPT_V101_PUBLIC_RELEASE_SURFACE_CONSISTENCY_D1_D5`
(Issue #96) による最小限のpublic release surface (`README.md`, `pyproject.toml`,
`SECURITY.md`, `CITATION.cff`) 同期作業のみである。

```text
OBSERVED_AT_UTC=2026-09-22T07:40:00Z
AS_BUILT_REF=f384e6acc01cd3d7a1992e931faba94e36f523a3
AS_BUILT_TREE_ENTRY_COUNT=978
AS_BUILT_BLOB_COUNT=801
AS_BUILT_DIRECTORY_COUNT=177
AS_BUILT_TREE_TRUNCATED=false

GOVERNING_ISSUE=#92
GOVERNING_ISSUE_V101=#96
V1_0_0_TAG=v1.0.0
V1_0_0_RELEASED=true
PHASE_22_IMPLEMENTED=true
V1_0_1_SURFACE_SYNC_IN_PROGRESS=true
```

`src/`パッケージ・schema・contract一式に構造変更はなく、本節が反映するのはaccepted-main
identity (§28自身のAS_BUILT_REF) の前進と、v1.0.0 release/tag boundaryの確定のみである。
`CITATION.cff`はrepository rootへ新規追加される非`src/`メタデータファイルであり、architecture
上のkernel_surfaceには属さない。

---

# 29. `development_binding.executor_selection` module addition (Issue #102, Decision 0003)

既存package`development_binding/`(§7.1)内へ新module`executor_selection.py`を追加した。
新しい`src/`トップレベルpackageもKernel elementも追加しない -- 既存の
「Current repository development-role and command policy evaluation」責務の内側に
留まる拡張である。`policy.py`・`evaluation.py`・`adoption_record.py`・`errors.py`は
既存の責務を保ったまま拡張され(`policy.py`へ`GITHUB_COPILOT`・`EXECUTOR_PROVIDERS`等、
`errors.py`へ`ExecutorSelectionError`)、新規のparallel evaluatorやparallel Kernel
Bindingは作られていない。

```text
GOVERNING_ISSUE=#102
NEW_TOP_LEVEL_PACKAGE_ADDED=false
NEW_KERNEL_ELEMENT_ADDED=false
EXISTING_PACKAGE_EXTENDED=development_binding
NEW_MODULE=development_binding.executor_selection
PARALLEL_EVALUATOR_CREATED=false
```

## Latest observed as-built baseline

The dated trees and overlays above remain historical observations. The latest observed
accepted-main tree is PR #114's merge, fetched and traversed recursively without
truncation. This snapshot contains 832 blobs and 179 directories, or 1,011 total tree
entries. It includes the Decision 0004 review-control implementation. It excludes all
new files and behavior proposed in draft PR #115. Tree presence alone establishes no
runtime property or new phase acceptance.

```text
OBSERVED_AT_UTC=2026-10-09T02:08:57Z
AS_BUILT_REF=dd79f7e20b2835e8b709548fe15fb3d4d832d013
AS_BUILT_TREE_COMPLETE=true
AS_BUILT_TREE_ENTRY_COUNT=1011
AS_BUILT_BLOB_COUNT=832
AS_BUILT_DIRECTORY_COUNT=179
AS_BUILT_TREE_TRUNCATED=false
OBSERVATION_SOURCE=git_ls_tree_recursive_with_tree_entries
TARGET_TREE_IS_NOT_IMPLEMENTATION_EVIDENCE=true
```
