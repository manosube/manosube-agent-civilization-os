# MANOSUBE for Claude Code

This plugin lets a Claude Code session present the verified Project State that an existing
MANOSUBE Store already holds. It contributes one manually invoked, read-only skill,
`/manosube:resume`, which calls the existing `manosube boot` route once and re-presents the
fields that call returned. Canonical State, Authority and Evidence stay owned by the Kernel
and the Store; the plugin adds no new kernel semantics and performs no Canonical Change.

Install it from this repository's own marketplace:

```sh
/plugin install manosube --marketplace manosube/manosube-agent-civilization-os
```

## Before the first use

Install the package and create a Store by following
[the offline quickstart](../../examples/01_minimal_kernel_cycle/README.md). The skill does
not install anything, does not create a project and does not search for a Store. Preparation
and resumption are separate steps on purpose.

## What the skill asks for

The operator names all five inputs: the absolute path of the `manosube` executable (normally
`<repo>/.venv/bin/manosube`, because `manosube` is not on `PATH` outside that virtualenv),
the Store root, the `01_SCHEMA` root, the project id, and the Project Binding id. Nothing is
discovered or defaulted.

## What it reports

The Objective the state is bound to, copied from the Boot result: its statement, its
evidence-judgeable target predicates, its id, revision, status, completion policy, boundary
reference and constitutional constraints. An identifier alone does not say what a project is
for, so a resumed session reports the Objective before the identifiers, and quotes it rather
than paraphrasing it.

Then six observation points copied from the Boot result — project id, Project Binding id,
Objective Revision id, Authority Rule id, Canonical State revision and semantic fingerprint
— together with the `open_differences`, `unresolved_contradictions` and `active_changes`
bookkeeping lists. Those lists hold references, so a difference's content is reported as
`UNOBSERVED` through this route. A field the Boot result did not carry is reported as
`UNOBSERVED` rather than filled in.

## Passing the five values safely

The skill is run through a shell, so its prescribed command wraps every operator value in
single quotes. Inside double quotes a shell still expands `$VAR`, `$(...)` and a backtick,
which would hand the adapter a Store the operator never named. The suite proves the
prescribed shape delivers spaces, both quote characters, command substitutions, backticks
and newlines unchanged, and runs the refused double-quoted shape as a negative control.

## Boundaries

The adapter runs `boot` and nothing else: the subcommand is a literal in the script, so
`init` cannot be reached through it. The executable must be given as an absolute path to an
existing executable file; there is no `PATH` lookup and no environment fallback. The child
process is launched from an argument list with no shell, so no input is interpreted as shell
syntax. A non-zero exit is passed through with the existing CLI's own typed error object and
is never re-presented as a restored state. The plugin ships no blanket tool pre-authorization:
the operator approves each invocation, including which executable it names.

`boot` appends work-time coordination records on every call, which the CLI contract allows
because a coordination commit cannot advance Canonical State. Continuity is therefore judged
by `state_revision` and `semantic_fingerprint`, not by the Store's file count.

## Status

Version 0.1.0. Linux with Python 3.12 or newer, matching the repository's tested target;
native Windows execution is unsupported, and WSL is the Windows route. Independent
reproduction reports are welcome on
[Issue #100](https://github.com/manosube/manosube-agent-civilization-os/issues/100).
