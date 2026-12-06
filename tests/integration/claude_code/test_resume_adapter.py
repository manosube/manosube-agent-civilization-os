"""Decisive proofs for the Claude Code resume adapter (Issue #125).

The adapter under test is ``integrations/claude-code/skills/resume/scripts/
manosube_resume.py``. It is not part of the installed package: it is a thin, read-only
caller of the existing ``manosube boot`` route, exercised here as a real subprocess
against a real Store, exactly the way a Claude Code session would run it.

What these tests establish, and what they deliberately do not:

* The six Boot-derived observation points #125 names, plus the unresolved bookkeeping
  lists, are obtainable through the adapter from a real Store.
* A Store whose ``open_differences`` is non-empty is reachable through the existing
  genesis route, so a non-empty unresolved list is presented as a *reference* and its
  content is reported unobserved. The fixture is controlled genesis input derived from the
  repository's own public sample -- it is not a Difference produced by a Reflow cycle, and
  these tests claim nothing about Reflow.
* Every existing CLI refusal -- Binding mismatch, project mismatch, unreachable root, and
  four Store-inconsistency shapes -- survives the adapter with its own typed error object
  and its own non-zero exit. The adapter never re-presents a refusal as a restored state.
* The adapter refuses an executable it has not vetted, and reaches ``boot`` only: the
  subcommand is a literal in the script, and arguments cross the process boundary through
  an argv list rather than a shell string.
* ``boot`` leaves Canonical State's ``state_revision`` and ``semantic_fingerprint``
  unchanged while the Store's own coordination ledger grows, which is the distinction
  ``05_CLI/CLI_CONTRACT.md`` draws and the one #125's state-preservation condition needs.

These are harness-behaviour proofs over controlled inputs. They are not evidence of an
interactive Claude Code installation, which stays unobserved until a Human performs it.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

import pytest

from manosube_agent_civilization.state import fingerprint_project_state

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
SCHEMA_ROOT = REPOSITORY_ROOT / "01_SCHEMA"
PUBLIC_GENESIS_MANIFEST = (
    REPOSITORY_ROOT / "examples" / "01_minimal_kernel_cycle" / "genesis.json"
)
ADAPTER = (
    REPOSITORY_ROOT
    / "integrations"
    / "claude-code"
    / "skills"
    / "resume"
    / "scripts"
    / "manosube_resume.py"
)

#: The Difference reference the derived fixture declares at genesis. It names no record on
#: purpose: ``boot`` returns the reference list itself, never a resolved Difference body.
FIXTURE_DIFFERENCE_REF = {"kind": "difference", "id": "D-ISSUE125-FIXTURE-0001"}


def _manosube_executable() -> Path:
    """Return the installed ``manosube`` console script, or skip with the reason."""
    for candidate in (
        Path(sys.executable).parent / "manosube",
        Path(shutil.which("manosube") or "/nonexistent"),
    ):
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
    pytest.skip(
        "the manosube console script is not installed in this environment; "
        "install the package first (python -m pip install -c requirements-ci.txt -e .)"
    )


@pytest.fixture(scope="module")
def manosube_bin() -> Path:
    return _manosube_executable()


def _initialized_store(
    tmp_path: Path, manosube_bin: Path, manifest: Path, *, name: str = "store"
) -> tuple[Path, str, str]:
    """Create a Store through the existing ``init`` route and return its identifiers."""
    store_root = tmp_path / name
    completed = subprocess.run(  # noqa: S603 -- vetted console script, fixed test argv
        [
            str(manosube_bin),
            "init",
            "--store-root",
            str(store_root),
            "--schema-root",
            str(SCHEMA_ROOT),
            "--manifest",
            str(manifest),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    receipt = json.loads(completed.stdout)
    return store_root, receipt["project_id"], receipt["project_binding_id"]


def _derived_open_difference_manifest(tmp_path: Path) -> Path:
    """Derive a genesis manifest that declares one open Difference reference.

    The manifest is the repository's own public sample with ``open_differences`` populated
    and the semantic fingerprint recomputed through the installed Kernel's own
    :func:`fingerprint_project_state`. No schema, Kernel or CLI behaviour is altered, and
    the public test identity it carries stays a disposable demonstration identity.
    """
    manifest = json.loads(PUBLIC_GENESIS_MANIFEST.read_text(encoding="utf-8"))
    genesis_state = manifest["binding"]["genesis_state"]
    genesis_state["semantic_state"]["open_differences"] = [dict(FIXTURE_DIFFERENCE_REF)]
    genesis_state["semantic_fingerprint"] = fingerprint_project_state(genesis_state).as_dict()
    derived = tmp_path / "genesis_with_open_difference.json"
    derived.write_text(json.dumps(manifest, ensure_ascii=False) + "\n", encoding="utf-8")
    return derived


def _run_adapter(
    *,
    manosube_bin: str,
    store_root: str,
    schema_root: str = str(SCHEMA_ROOT),
    project_id: str,
    project_binding_id: str,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 -- this interpreter and the in-tree adapter only
        [
            sys.executable,
            str(ADAPTER),
            "--manosube-bin",
            manosube_bin,
            "--store-root",
            store_root,
            "--schema-root",
            schema_root,
            "--project-id",
            project_id,
            "--project-binding-id",
            project_binding_id,
        ],
        capture_output=True,
        text=True,
        check=False,
    )


def _project_paths(store_root: Path, project_id: str) -> Path:
    return store_root / "projects" / project_id


def _canonical_indicators(store_root: Path, project_id: str) -> dict[str, Any]:
    """Read the three indicators #125's state-preservation condition separates."""
    project = _project_paths(store_root, project_id)
    current = json.loads((project / "state" / "current.json").read_text(encoding="utf-8"))
    transitions = (project / "events" / "transitions.jsonl").read_text(encoding="utf-8")
    ledger_path = project / "coordination" / "ledger.jsonl"
    ledger = ledger_path.read_text(encoding="utf-8") if ledger_path.is_file() else ""
    return {
        "state_revision": current["state_revision"],
        "semantic_fingerprint": current["semantic_fingerprint"],
        "state_transition_lines": len([line for line in transitions.splitlines() if line]),
        "coordination_ledger_lines": len([line for line in ledger.splitlines() if line]),
    }


def test_adapter_presents_the_boot_observation_points(
    tmp_path: Path, manosube_bin: Path
) -> None:
    store_root, project_id, binding_id = _initialized_store(
        tmp_path, manosube_bin, PUBLIC_GENESIS_MANIFEST
    )

    completed = _run_adapter(
        manosube_bin=str(manosube_bin),
        store_root=str(store_root),
        project_id=project_id,
        project_binding_id=binding_id,
    )

    assert completed.returncode == 0, completed.stderr
    projection = json.loads(completed.stdout)
    points = projection["observation_points"]
    assert points["project_id"] == project_id
    assert points["project_binding_id"] == binding_id
    assert points["objective_revision_id"] != "UNOBSERVED"
    assert points["authority_rule_id"] != "UNOBSERVED"
    assert points["state_revision"] == 0
    assert points["semantic_fingerprint"]["profile"] == "MANOSUBE-STATE-SHA256-0.1"
    assert len(points["semantic_fingerprint"]["digest"]) == 64
    assert projection["invoked_subcommand"] == "boot"
    # An empty bookkeeping list is reported as the empty list it is, never as an absence
    # of remaining work and never as content this route observed.
    assert projection["unresolved"]["open_differences"] == []
    assert projection["unresolved"]["reference_only"] is True
    assert projection["unresolved"]["difference_content_observed"] is False


def test_adapter_agrees_with_a_direct_cli_call_on_every_observation_point(
    tmp_path: Path, manosube_bin: Path
) -> None:
    store_root, project_id, binding_id = _initialized_store(
        tmp_path, manosube_bin, PUBLIC_GENESIS_MANIFEST
    )
    direct = subprocess.run(  # noqa: S603 -- vetted console script, fixed test argv
        [
            str(manosube_bin),
            "boot",
            "--store-root",
            str(store_root),
            "--schema-root",
            str(SCHEMA_ROOT),
            "--project-id",
            project_id,
            "--project-binding-id",
            binding_id,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert direct.stderr == ""
    boot_document = json.loads(direct.stdout)

    completed = _run_adapter(
        manosube_bin=str(manosube_bin),
        store_root=str(store_root),
        project_id=project_id,
        project_binding_id=binding_id,
    )

    assert completed.returncode == 0, completed.stderr
    points = json.loads(completed.stdout)["observation_points"]
    assert points["project_id"] == boot_document["project_id"]
    assert points["project_binding_id"] == boot_document["project_binding_id"]
    assert points["objective_revision_id"] == boot_document["objective_revision_id"]
    assert points["authority_rule_id"] == boot_document["authority_rule_id"]
    assert points["state_revision"] == boot_document["current_state"]["state_revision"]
    assert (
        points["semantic_fingerprint"] == boot_document["current_state"]["semantic_fingerprint"]
    )


def test_a_non_empty_open_difference_is_presented_as_a_reference_with_unobserved_content(
    tmp_path: Path, manosube_bin: Path
) -> None:
    manifest = _derived_open_difference_manifest(tmp_path)
    store_root, project_id, binding_id = _initialized_store(
        tmp_path, manosube_bin, manifest, name="store-with-open-difference"
    )

    completed = _run_adapter(
        manosube_bin=str(manosube_bin),
        store_root=str(store_root),
        project_id=project_id,
        project_binding_id=binding_id,
    )

    assert completed.returncode == 0, completed.stderr
    unresolved = json.loads(completed.stdout)["unresolved"]
    assert unresolved["open_differences"] == [FIXTURE_DIFFERENCE_REF]
    assert unresolved["reference_only"] is True
    assert unresolved["difference_content_observed"] is False
    # The reference is all this route carries: no Difference body is present anywhere in
    # the projection, so nothing can be mistaken for observed Difference content.
    assert "status" not in unresolved["open_differences"][0]


@pytest.mark.parametrize(
    ("case", "expected_error"),
    [
        ("binding_mismatch", "BootNotFoundError"),
        ("project_mismatch", "BootNotFoundError"),
        ("store_unreachable", "CLIInvalidRootError"),
        ("schema_unreachable", "CLIInvalidRootError"),
    ],
)
def test_existing_cli_refusals_survive_the_adapter(
    tmp_path: Path, manosube_bin: Path, case: str, expected_error: str
) -> None:
    store_root, project_id, binding_id = _initialized_store(
        tmp_path, manosube_bin, PUBLIC_GENESIS_MANIFEST
    )
    arguments = {
        "manosube_bin": str(manosube_bin),
        "store_root": str(store_root),
        "project_id": project_id,
        "project_binding_id": binding_id,
    }
    if case == "binding_mismatch":
        arguments["project_binding_id"] = "PROJBIND-NOT-THIS-ONE"
    elif case == "project_mismatch":
        arguments["project_id"] = "PRJ-NOT-THIS-ONE"
    elif case == "store_unreachable":
        arguments["store_root"] = str(tmp_path / "absent-store")
    else:
        arguments["schema_root"] = str(tmp_path / "absent-schema")

    completed = _run_adapter(**arguments)

    assert completed.returncode != 0
    assert completed.stdout == ""
    assert json.loads(completed.stderr)["error"] == expected_error


@pytest.mark.parametrize(
    ("case", "expected_error"),
    [
        ("unreadable_current_view", "CorruptStoreError"),
        ("tampered_semantic_state", "CorruptStoreError"),
        ("missing_binding_record", "BootNotFoundError"),
        ("missing_objective_revision_record", "BootNotFoundError"),
    ],
)
def test_store_inconsistency_refusals_survive_the_adapter(
    tmp_path: Path, manosube_bin: Path, case: str, expected_error: str
) -> None:
    store_root, project_id, binding_id = _initialized_store(
        tmp_path, manosube_bin, PUBLIC_GENESIS_MANIFEST, name=f"store-{case}"
    )
    project = _project_paths(store_root, project_id)
    current_view = project / "state" / "current.json"

    if case == "unreadable_current_view":
        current_view.write_text("not json", encoding="utf-8")
    elif case == "tampered_semantic_state":
        document = json.loads(current_view.read_text(encoding="utf-8"))
        document["semantic_state"]["open_differences"] = [
            {"kind": "difference", "id": "D-TAMPERED-0001"}
        ]
        current_view.write_text(json.dumps(document), encoding="utf-8")
    elif case == "missing_binding_record":
        (project / "records" / "project_binding" / f"{binding_id}.json").unlink()
    else:
        objective_records = project / "records" / "objective_revision"
        next(iter(objective_records.iterdir())).unlink()

    completed = _run_adapter(
        manosube_bin=str(manosube_bin),
        store_root=str(store_root),
        project_id=project_id,
        project_binding_id=binding_id,
    )

    assert completed.returncode != 0
    assert completed.stdout == ""
    assert json.loads(completed.stderr)["error"] == expected_error


@pytest.mark.parametrize("case", ["relative_path", "missing_file", "not_executable"])
def test_adapter_refuses_an_executable_it_has_not_vetted(tmp_path: Path, case: str) -> None:
    if case == "relative_path":
        candidate = "./manosube"
    elif case == "missing_file":
        candidate = str(tmp_path / "absent-binary")
    else:
        not_executable = tmp_path / "not-executable"
        not_executable.write_text("#!/bin/sh\n", encoding="utf-8")
        not_executable.chmod(0o644)
        candidate = str(not_executable)

    completed = _run_adapter(
        manosube_bin=candidate,
        store_root=str(tmp_path),
        project_id="PRJ-ANY",
        project_binding_id="PROJBIND-ANY",
    )

    assert completed.returncode != 0
    assert completed.stdout == ""
    assert json.loads(completed.stderr)["error"] == "AdapterRefusal"


def test_adapter_reaches_boot_only_and_crosses_the_boundary_without_a_shell(
    tmp_path: Path,
) -> None:
    """A recording stub proves the subcommand and the exact argv the adapter passes."""
    recorded = tmp_path / "argv.json"
    stub = tmp_path / "recording-manosube"
    stub.write_text(
        "#!/usr/bin/env python3\n"
        "import json, sys\n"
        f"json.dump(sys.argv[1:], open({str(recorded)!r}, 'w'))\n"
        "json.dump({'project_id': 'PRJ-STUB', 'project_binding_id': 'PROJBIND-STUB',\n"
        "           'objective_revision_id': 'OBJ-STUB', 'authority_rule_id': 'AUTH-STUB',\n"
        "           'current_state': {'state_revision': 7, 'semantic_state': {}}}, sys.stdout)\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)
    # A directory name and a project id that a shell would rewrite if either ever reached
    # one. They must arrive at the child byte-for-byte instead.
    hostile_store = tmp_path / "store; touch pwned"
    hostile_store.mkdir()
    hostile_project = "PRJ-$(touch pwned)-`id`-&-|"

    completed = _run_adapter(
        manosube_bin=str(stub),
        store_root=str(hostile_store),
        project_id=hostile_project,
        project_binding_id="PROJBIND-STUB",
    )

    assert completed.returncode == 0, completed.stderr
    passed = json.loads(recorded.read_text(encoding="utf-8"))
    assert passed[0] == "boot"
    assert "init" not in passed
    assert passed[passed.index("--project-id") + 1] == hostile_project
    assert passed[passed.index("--store-root") + 1] == str(hostile_store)
    assert not (hostile_store / "pwned").exists()
    assert not (tmp_path / "pwned").exists()
    # A field the stub's document does not carry is reported unobserved, not invented.
    projection = json.loads(completed.stdout)
    assert projection["observation_points"]["semantic_fingerprint"] == "UNOBSERVED"
    assert projection["unresolved"]["open_differences"] == "UNOBSERVED"


def test_adapter_refuses_a_zero_exit_whose_stdout_is_not_a_boot_document(
    tmp_path: Path,
) -> None:
    stub = tmp_path / "silent-manosube"
    stub.write_text("#!/bin/sh\nprintf 'ok'\n", encoding="utf-8")
    stub.chmod(0o755)

    completed = _run_adapter(
        manosube_bin=str(stub),
        store_root=str(tmp_path),
        project_id="PRJ-ANY",
        project_binding_id="PROJBIND-ANY",
    )

    assert completed.returncode != 0
    assert completed.stdout == ""
    assert json.loads(completed.stderr)["error"] == "AdapterRefusal"


def test_resuming_leaves_canonical_state_unchanged_while_the_ledger_grows(
    tmp_path: Path, manosube_bin: Path
) -> None:
    store_root, project_id, binding_id = _initialized_store(
        tmp_path, manosube_bin, PUBLIC_GENESIS_MANIFEST
    )
    before = _canonical_indicators(store_root, project_id)

    for _ in range(2):
        completed = _run_adapter(
            manosube_bin=str(manosube_bin),
            store_root=str(store_root),
            project_id=project_id,
            project_binding_id=binding_id,
        )
        assert completed.returncode == 0, completed.stderr

    after = _canonical_indicators(store_root, project_id)

    # Canonical State is unchanged: the two indicators #125 names are identical.
    assert after["state_revision"] == before["state_revision"]
    assert after["semantic_fingerprint"] == before["semantic_fingerprint"]
    # No Canonical Change was produced by resuming.
    assert after["state_transition_lines"] == before["state_transition_lines"]
    # The Store did not stand still: the orthogonal coordination ledger grew, which the CLI
    # contract permits precisely because a coordination commit cannot advance Project State.
    assert after["coordination_ledger_lines"] > before["coordination_ledger_lines"]
