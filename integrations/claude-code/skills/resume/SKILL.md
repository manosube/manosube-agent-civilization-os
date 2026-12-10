---
name: resume
description: Restore and present a MANOSUBE Project State from an explicitly named Store through the existing manosube boot. Read-only; the operator names the Store, the Binding and the manosube executable.
disable-model-invocation: true
---

# Resume a MANOSUBE project (read-only)

Present the verified Project State an existing MANOSUBE Store already holds, together with
the Objective that state is bound to. This skill calls one existing route, `manosube boot`,
and shows what that call returned. It owns no Canonical State, decides no Authority and
accepts no completion.

## What this skill must not do

- **Never run `manosube init`.** Initialization is a separate operator step. If the Store is
  not initialized, report that and stop.
- **Never guess a path, a project id or a binding id.** Every value comes from the operator.
  If one is missing, ask for it. Do not search the filesystem for a Store or a virtualenv.
- **Never present a failure as a resumption.** If the command exits non-zero, show its error
  object as-is and state that the state was not restored. Do not retry with different
  arguments and do not substitute a different Store.
- **Never describe the content of an unresolved difference.** `boot` returns references
  only. Report each reference, and report its content as `UNOBSERVED`.
- **Never paraphrase the Objective.** Quote its `statement` and its target predicates as
  they are returned. Do not restate them as a plan, a judgement of progress, or a next step.
- **Never report a value the output did not carry.** A field reported as `UNOBSERVED` stays
  `UNOBSERVED`.

## What the operator must provide

Ask for these five values and use them exactly as given:

| Value | Meaning |
|---|---|
| `MANOSUBE_BIN` | Absolute path to the `manosube` executable, normally `<repo>/.venv/bin/manosube`. Outside that virtualenv `manosube` is not on `PATH`. |
| `STORE_ROOT` | The Store directory to read. |
| `SCHEMA_ROOT` | The `01_SCHEMA` directory of the matching installation. |
| `PROJECT_ID` | The project to restore. |
| `PROJECT_BINDING_ID` | The Project Binding the operator chose. |

## The one command

Each of the five values is a separate argument, and every one of them is wrapped in **single
quotes**:

```sh
python3 "${CLAUDE_SKILL_DIR}/scripts/manosube_resume.py" \
  --manosube-bin '<MANOSUBE_BIN>' \
  --store-root '<STORE_ROOT>' \
  --schema-root '<SCHEMA_ROOT>' \
  --project-id '<PROJECT_ID>' \
  --project-binding-id '<PROJECT_BINDING_ID>'
```

**Single quotes, never double quotes.** This command is run through a shell, and inside
double quotes a shell still expands `$VAR`, `$(...)` and a backtick. A Store path or a
project id that happens to contain one of those characters would then be rewritten before
the adapter ever saw it, and the adapter would read a Store the operator did not name.
Inside single quotes nothing is expanded, so each value reaches the adapter byte for byte.

If a value itself contains a single quote, close the quoted run, add `'\''`, and reopen it —
`it's` is written `'it'\''s'`. Never drop the quoting to work around a character, and never
build the command by pasting a value into a longer string first.

This skill ships no pre-authorization for that command. The operator approves the exact
invocation, including which executable it names, each time it runs.

## Reporting the result

On exit 0, report four things.

**1. The Objective, from the `objective` block.** Quote `statement`, then list each entry of
`target_predicates` with its `subject`, `operator`, `expected_value` and `criticality`. Give
`objective_id`, `revision` and `status`, and name the `completion_policy` mode. This is what
the project is for; report it before the identifiers.

**2. The observation points, from `observation_points`, verbatim:**

```text
project_id, project_binding_id, objective_revision_id, authority_rule_id,
state_revision, semantic_fingerprint (profile and digest)
```

**3. The unresolved bookkeeping lists** `open_differences`, `unresolved_contradictions` and
`active_changes`. An empty list means that this Store records nothing unresolved in that
list — say that, and do not call it "no remaining work". A non-empty list is a list of
references: show each `kind` and `id`, and state that the difference's content is
`UNOBSERVED` through this route.

**4. `authority_rule_action_kinds`**, the permitted action kinds the Binding's own Authority
Rule declares. Do not infer any further permission from it.

On a non-zero exit, show the error object from stderr unchanged and stop.

## Canonical State continuity

`boot` appends its own work-time coordination records, so the Store's file set grows on
every call while Canonical State does not move. Judge continuity by `state_revision` and
`semantic_fingerprint` alone, as `05_CLI/CLI_CONTRACT.md` describes; a changed file count is
not a changed Canonical State, and this skill performs no Canonical Change.

## Getting a Store to read

An operator with no Store yet can follow `examples/01_minimal_kernel_cycle/README.md` to
install the package and create a disposable demonstration project. That preparation is a
separate step from resuming, and this skill does not perform it.
