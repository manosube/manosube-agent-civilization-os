#!/usr/bin/env python3
"""Thin read-only adapter: call the existing ``manosube boot`` and project its own fields.

This script owns no Canonical State, no Authority decision and no Evidence. It performs
exactly one existing-route call -- ``<manosube-bin> boot`` with four explicit arguments --
and re-presents fields that call already returned. It never mints, infers, completes or
reinterprets a value, and it never converts a non-zero exit into a success.

Three boundaries are deliberate:

1. **The executable is named by the operator, never discovered.** ``--manosube-bin`` must be
   an absolute path to an existing, executable regular file. There is no ``PATH`` lookup, no
   environment-variable fallback, no virtualenv search and no default. A relative path, a
   directory, a non-executable file or a missing file is refused before any process starts.
   The adapter is therefore not a general "run any program" wrapper that a blanket
   pre-authorization could widen: each invocation names its target, and the operator sees
   that target in the command the skill asks to run.
2. **No shell.** The child is launched from an argv list with ``shell=False``. No argument is
   interpolated into a shell string, so no store path, project id or binding id can be read
   as shell syntax.
3. **Read-only by construction.** ``boot`` is the only subcommand this script can invoke; the
   subcommand is a literal here, not an argument. ``init`` is never called, so this script
   cannot create or initialize a project.

``--store-root`` and ``--schema-root`` are deliberately *not* pre-validated here. They are
passed to the existing CLI unchanged so that an unreachable or inconsistent root is refused
by the existing route, with the existing route's own typed error object, rather than being
masked by a second opinion this adapter would have to keep in step with it.

Per ``05_CLI/CLI_CONTRACT.md``, ``boot`` writes its own work-time coordination records
through ``FileStateStore.commit_coordination_record``, which cannot advance Canonical State.
Canonical State continuity is therefore read from ``state_revision`` and
``semantic_fingerprint``, never from whole-Store immutability.

``boot`` returns unresolved differences as references only. This script copies those
references verbatim and reports ``reference_only: true``; it never describes a difference's
content, which stays ``UNOBSERVED`` until an existing route resolves it.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

ADAPTER_NAME = "manosube-resume"
ADAPTER_VERSION = "0.2.0"
UNOBSERVED = "UNOBSERVED"

#: The seven observation points #125 names, as a (output key, boot key) pair each. The
#: last two are read from ``current_state``; the first four from the top-level document.
TOP_LEVEL_POINTS: tuple[tuple[str, str], ...] = (
    ("project_id", "project_id"),
    ("project_binding_id", "project_binding_id"),
    ("objective_revision_id", "objective_revision_id"),
    ("authority_rule_id", "authority_rule_id"),
)
CURRENT_STATE_POINTS: tuple[tuple[str, str], ...] = (
    ("state_revision", "state_revision"),
    ("semantic_fingerprint", "semantic_fingerprint"),
)
#: Kernel bookkeeping lists this adapter re-presents verbatim, never summarizes.
UNRESOLVED_FIELDS: tuple[str, ...] = (
    "open_differences",
    "unresolved_contradictions",
    "active_changes",
)
#: The Objective's own fields, copied out of ``boot``'s ``objective_revision`` verbatim.
#: An identifier alone does not say what the project is for, so the Objective's statement
#: and its evidence-judgeable target predicates are carried too -- never paraphrased,
#: never summarized, and never reordered into a judgement of progress.
OBJECTIVE_FIELDS: tuple[str, ...] = (
    "objective_id",
    "objective_revision_id",
    "revision",
    "status",
    "statement",
    "target_predicates",
    "completion_policy",
    "boundary_ref",
    "constitutional_constraints",
)


class AdapterError(Exception):
    """A refusal this adapter itself owns, reported as typed JSON on stderr."""


def _fail(error: str, message: str) -> int:
    json.dump({"error": error, "message": message}, sys.stderr)
    sys.stderr.write("\n")
    return 1


def _checked_executable(raw: str) -> Path:
    """Return *raw* as a vetted absolute path to an executable regular file."""
    candidate = Path(raw)
    if not candidate.is_absolute():
        raise AdapterError(
            "--manosube-bin must be an absolute path; "
            "name the interpreter's own manosube explicitly"
        )
    if candidate.is_symlink():
        candidate = candidate.resolve(strict=False)
    if not candidate.is_file():
        raise AdapterError(f"--manosube-bin is not an existing regular file: {candidate}")
    if not os.access(candidate, os.X_OK):
        raise AdapterError(f"--manosube-bin is not executable: {candidate}")
    return candidate


def _run_boot(
    *,
    manosube_bin: Path,
    store_root: str,
    schema_root: str,
    project_id: str,
    project_binding_id: str,
) -> dict[str, Any]:
    """Invoke the existing ``boot`` route once and return its parsed document."""
    argv = [
        str(manosube_bin),
        "boot",
        "--store-root",
        store_root,
        "--schema-root",
        schema_root,
        "--project-id",
        project_id,
        "--project-binding-id",
        project_binding_id,
    ]
    completed = subprocess.run(  # noqa: S603 -- vetted absolute path, argv list, shell=False
        argv,
        capture_output=True,
        text=True,
        shell=False,
        check=False,
    )
    if completed.returncode != 0:
        # The existing CLI's own typed error is the answer. Pass it through unchanged and
        # keep its exit status: a refusal is never re-presented as a restored state.
        sys.stderr.write(completed.stderr)
        raise SystemExit(completed.returncode)
    try:
        document = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise AdapterError(f"boot exited 0 but stdout is not valid JSON: {exc}") from exc
    if type(document) is not dict:
        raise AdapterError("boot stdout is not a JSON object")
    return document


def _project(document: dict[str, Any]) -> dict[str, Any]:
    """Copy the observation points and bookkeeping lists out of *document*.

    A field the document does not carry becomes ``UNOBSERVED`` rather than a guess. A
    missing ``current_state`` is a broken contract, not a missing field, so it is refused.
    """
    current_state = document.get("current_state")
    if type(current_state) is not dict:
        raise AdapterError("boot document has no current_state object")
    semantic_state = current_state.get("semantic_state")
    if type(semantic_state) is not dict:
        raise AdapterError("boot document has no current_state.semantic_state object")

    observation_points: dict[str, Any] = {
        out_key: document.get(boot_key, UNOBSERVED) for out_key, boot_key in TOP_LEVEL_POINTS
    }
    observation_points.update(
        {
            out_key: current_state.get(boot_key, UNOBSERVED)
            for out_key, boot_key in CURRENT_STATE_POINTS
        }
    )

    unresolved: dict[str, Any] = {
        field: semantic_state.get(field, UNOBSERVED) for field in UNRESOLVED_FIELDS
    }
    # boot returns references, not difference bodies. Say so rather than letting a reader
    # mistake an empty or populated reference list for observed content.
    unresolved["reference_only"] = True
    unresolved["difference_content_observed"] = False

    authority_rule = document.get("authority_rule")
    action_kinds: Any = UNOBSERVED
    if type(authority_rule) is dict:
        action_kinds = authority_rule.get("action_kinds", UNOBSERVED)

    # The Objective itself, not only its identifier: a resumed session has to be able to
    # say what the project is for, and `boot` already returns the whole revision.
    objective_revision = document.get("objective_revision")
    objective: dict[str, Any]
    if type(objective_revision) is dict:
        objective = {field: objective_revision.get(field, UNOBSERVED) for field in OBJECTIVE_FIELDS}
    else:
        objective = dict.fromkeys(OBJECTIVE_FIELDS, UNOBSERVED)

    return {
        "adapter": ADAPTER_NAME,
        "adapter_version": ADAPTER_VERSION,
        "invoked_subcommand": "boot",
        "objective": objective,
        "observation_points": observation_points,
        "authority_rule_action_kinds": action_kinds,
        "human_authority_ref": document.get("human_authority_ref", UNOBSERVED),
        "unresolved": unresolved,
        "lineage_head_ref": current_state.get("lineage_head_ref", UNOBSERVED),
        "evidence_ref_count": (
            len(current_state["evidence_refs"])
            if type(current_state.get("evidence_refs")) is list
            else UNOBSERVED
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="manosube_resume.py",
        description="Call the existing manosube boot once and re-present its own fields.",
        allow_abbrev=False,
    )
    parser.add_argument("--manosube-bin", required=True)
    parser.add_argument("--store-root", required=True)
    parser.add_argument("--schema-root", required=True)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--project-binding-id", required=True)
    args = parser.parse_args(argv)

    try:
        document = _run_boot(
            manosube_bin=_checked_executable(args.manosube_bin),
            store_root=args.store_root,
            schema_root=args.schema_root,
            project_id=args.project_id,
            project_binding_id=args.project_binding_id,
        )
        projection = _project(document)
    except AdapterError as exc:
        return _fail("AdapterRefusal", str(exc))

    json.dump(projection, sys.stdout, ensure_ascii=False, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
