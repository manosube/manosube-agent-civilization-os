# MANOSUBE Agent Civilization OS

**AIエージェント自然循環統治カーネル** — an AI agent natural-cycle governance kernel.

`/manosube:resume` は、利用者が用意したMANOSUBE CLIとローカルStoreを使い、
検証済みの目的・権限・状態を読み戻します。利用者が指定したCLIを、その場で
承認された `boot` コマンドで1回呼び出します。正準状態を読み戻す機能です。

`/manosube:resume` reads back a verified Project State from an operator-selected
local Store. Claude Code asks for approval to run one `boot` command through the
operator's separately installed MANOSUBE CLI.

```text
OBJECTIVE → STATE → OBSERVATION → DIFFERENCE → AUTHORITY → CHANGE → EVIDENCE → REFLOW → STATE
```

- **知能を永続化するな。状態を永続化せよ。** Persist state.
- **仕事を管理するな。差異を閉じよ。** Close the difference.

## Before the first use

Use Linux or WSL with Python 3.12 or later and install the MANOSUBE CLI separately.
Follow the [offline quickstart](../../examples/01_minimal_kernel_cycle/README.md)
to prepare the public sample Store. The Skill asks for the absolute paths to the
CLI, Store and `01_SCHEMA`, plus the Project ID and Project Binding ID. The
operator approves the exact invocation through Claude Code.

## Data handling

The CLI reads the operator's named Store. A real Store can contain user-entered
project information, including personal or confidential data. The full Boot JSON
enters Claude Code as tool output and can enter the model context and session
history. The Skill limits the fields it presents in the reply. Use a Store whose
contents the operator is authorized to send to their Claude Code session.

The bundle contains no executable files, hooks or MCP servers. It does not
install or download the CLI, and MANOSUBE operates no receiving service for this
bundle. Boot can append start and terminal work-time coordination records,
including timestamps, references and failure diagnostics, to the operator's
local Store. Those records do not advance the canonical state revision or
fingerprint. Claude Code's data handling follows the user's Claude account and
configuration.

## Version and support

Version 0.3.1. This is the Claude Directory candidate bundle. The separately
distributed Marketplace bundle remains available at the
[0.3.0 tag](https://github.com/manosube/manosube-agent-civilization-os/tree/manosube--v0.3.0).
See [Issue #126](https://github.com/manosube/manosube-agent-civilization-os/issues/126)
for the listing scope and reproduction evidence.
