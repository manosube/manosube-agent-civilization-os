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
* The boundary *before* the adapter is covered too (Structural Review Round 1, F1): the
  command ``SKILL.md`` prescribes is run through a real shell with values a shell would
  otherwise rewrite, and every one of them arrives at the adapter byte for byte. The
  refused double-quoted shape is run as a negative control, so the fix is shown to close a
  real rewrite rather than a stylistic preference.
* The Objective itself is presented, not only its identifier (Structural Review Round 1,
  F2): the Objective's ``statement`` and its target predicates are copied out of the Boot
  result and checked field by field against a direct CLI call.
* ``boot`` leaves Canonical State's ``state_revision`` and ``semantic_fingerprint``
  unchanged while the Store's own coordination ledger grows, which is the distinction
  ``05_CLI/CLI_CONTRACT.md`` draws and the one #125's state-preservation condition needs.

These are harness-behaviour proofs over controlled inputs. They are not evidence of an
interactive Claude Code installation, which stays unobserved until a Human performs it.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import struct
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
SKILL_DOCUMENT = (
    REPOSITORY_ROOT / "integrations" / "claude-code" / "skills" / "resume" / "SKILL.md"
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


def test_adapter_restores_the_same_state_from_different_working_directories(
    tmp_path: Path, manosube_bin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A sibling checkout and Store below the same parent reproduces the original
    # false refusal. All CLI inputs remain absolute and unchanged across processes.
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    (checkout / ".git").mkdir()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    store_root, project_id, binding_id = _initialized_store(
        tmp_path, manosube_bin, PUBLIC_GENESIS_MANIFEST
    )
    before = _canonical_indicators(store_root, project_id)
    observed = []
    for cwd in (REPOSITORY_ROOT, checkout, tmp_path, elsewhere):
        monkeypatch.chdir(cwd)
        completed = _run_adapter(
            manosube_bin=str(manosube_bin),
            store_root=str(store_root),
            project_id=project_id,
            project_binding_id=binding_id,
        )
        assert completed.returncode == 0, completed.stderr
        observed.append(json.loads(completed.stdout)["observation_points"])
    assert all(points == observed[0] for points in observed)
    after = _canonical_indicators(store_root, project_id)
    for key in ("state_revision", "semantic_fingerprint", "state_transition_lines"):
        assert after[key] == before[key]
    assert after["coordination_ledger_lines"] > before["coordination_ledger_lines"]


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
    stub = _recording_stub(tmp_path, recorded)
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


# --------------------------------------------------------------------------------------
# Structural Review Round 1 (PR #127): F1 -- the Skill -> shell -> adapter entry point
# --------------------------------------------------------------------------------------

#: Values a shell would rewrite if any of them reached one unquoted or double-quoted: a
#: command substitution, a backtick, a variable reference, both quote characters, a
#: newline, and the three control operators. Each must arrive at the adapter byte for byte.
HOSTILE_VALUES: dict[str, str] = {
    "store_root": "/opt/store $(touch pwned) `touch pwned` ${HOME} & | ; name",
    "schema_root": "/opt/schema with spaces and 'single' and \"double\" quotes",
    "project_id": "PRJ-$(id)-`id`-${PATH}",
    "project_binding_id": "PROJBIND-with\nnewline-and-'quote'",
}


def _recording_stub(tmp_path: Path, recorded: Path) -> Path:
    """An executable stand-in for ``manosube`` that records its argv and answers Boot."""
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
    return stub


def _skill_prescribed_command(manosube_bin: Path, values: dict[str, str]) -> str:
    """Build the command exactly as ``SKILL.md`` prescribes it: one single-quoted argument
    per operator value, assembled with POSIX quoting rather than string pasting."""
    return " ".join(
        [
            shlex.quote(sys.executable),
            shlex.quote(str(ADAPTER)),
            "--manosube-bin",
            shlex.quote(str(manosube_bin)),
            "--store-root",
            shlex.quote(values["store_root"]),
            "--schema-root",
            shlex.quote(values["schema_root"]),
            "--project-id",
            shlex.quote(values["project_id"]),
            "--project-binding-id",
            shlex.quote(values["project_binding_id"]),
        ]
    )


def test_skill_prescribed_shell_invocation_delivers_every_value_verbatim(
    tmp_path: Path,
) -> None:
    """F1: the entry point the Skill actually uses is a shell, so prove the quoting there.

    The adapter's own ``shell=False`` launch protects the adapter-to-CLI boundary. This
    test covers the boundary before it -- Skill text, to shell, to adapter -- by running
    the prescribed command through ``sh -c`` with values a shell would otherwise rewrite.
    """
    recorded = tmp_path / "argv.json"
    stub = _recording_stub(tmp_path, recorded)
    marker = tmp_path / "pwned"

    completed = subprocess.run(  # noqa: S603 -- the Skill's own prescribed command shape
        ["/bin/sh", "-c", _skill_prescribed_command(stub, HOSTILE_VALUES)],
        capture_output=True,
        text=True,
        check=False,
        cwd=tmp_path,
    )

    assert completed.returncode == 0, completed.stderr
    passed = json.loads(recorded.read_text(encoding="utf-8"))
    assert passed[0] == "boot"
    assert passed[passed.index("--store-root") + 1] == HOSTILE_VALUES["store_root"]
    assert passed[passed.index("--schema-root") + 1] == HOSTILE_VALUES["schema_root"]
    assert passed[passed.index("--project-id") + 1] == HOSTILE_VALUES["project_id"]
    assert (
        passed[passed.index("--project-binding-id") + 1]
        == HOSTILE_VALUES["project_binding_id"]
    )
    # Nothing in any value was executed on the way through.
    assert not marker.exists()
    assert not (tmp_path / "store").exists()


def test_skill_document_prescribes_single_quoted_arguments(tmp_path: Path) -> None:
    """F1: the prescribed shape is part of the contract, so the document states it.

    A later edit that reverts the template to double quotes would reopen the expansion
    this fix closes, and nothing else in the suite would notice.
    """
    document = SKILL_DOCUMENT.read_text(encoding="utf-8")
    for placeholder in (
        "MANOSUBE_BIN",
        "STORE_ROOT",
        "SCHEMA_ROOT",
        "PROJECT_ID",
        "PROJECT_BINDING_ID",
    ):
        assert f"'<{placeholder}>'" in document, placeholder
        assert f'"<{placeholder}>"' not in document, placeholder
    assert "Single quotes, never double quotes." in document


def test_double_quoting_the_same_values_would_have_rewritten_them(tmp_path: Path) -> None:
    """F1, the negative control: the refused shape is genuinely unsafe, not merely untidy.

    Double quotes are what the first revision of ``SKILL.md`` prescribed. Running the same
    command that way lets the shell expand a command substitution inside an operator value,
    which is exactly the rewrite the single-quoted shape prevents.
    """
    recorded = tmp_path / "argv.json"
    stub = _recording_stub(tmp_path, recorded)
    marker = tmp_path / "pwned"
    double_quoted = (
        f'{shlex.quote(sys.executable)} {shlex.quote(str(ADAPTER))} '
        f'--manosube-bin {shlex.quote(str(stub))} '
        f'--store-root "/opt/store $(touch {marker.name}) name" '
        f'--schema-root "/opt/schema" --project-id "PRJ-X" '
        f'--project-binding-id "PROJBIND-X"'
    )

    completed = subprocess.run(  # noqa: S603 -- the refused shape, run to prove it unsafe
        ["/bin/sh", "-c", double_quoted],
        capture_output=True,
        text=True,
        check=False,
        cwd=tmp_path,
    )

    assert completed.returncode == 0, completed.stderr
    passed = json.loads(recorded.read_text(encoding="utf-8"))
    # The shell ran the substitution and handed the adapter a value the operator never gave.
    assert marker.exists()
    assert passed[passed.index("--store-root") + 1] != (
        f"/opt/store $(touch {marker.name}) name"
    )


# --------------------------------------------------------------------------------------
# Structural Review Round 1 (PR #127): F2 -- the Objective itself, not only its identifier
# --------------------------------------------------------------------------------------


def test_adapter_presents_the_objective_itself_not_only_its_identifier(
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
    objective_revision = json.loads(direct.stdout)["objective_revision"]

    completed = _run_adapter(
        manosube_bin=str(manosube_bin),
        store_root=str(store_root),
        project_id=project_id,
        project_binding_id=binding_id,
    )

    assert completed.returncode == 0, completed.stderr
    objective = json.loads(completed.stdout)["objective"]
    # What the project is for, not merely which revision it is.
    assert objective["statement"] == objective_revision["statement"]
    assert objective["statement"] != "UNOBSERVED"
    assert objective["target_predicates"] == objective_revision["target_predicates"]
    assert objective["target_predicates"], "the Objective carries no target predicate"
    assert objective["objective_id"] == objective_revision["objective_id"]
    assert objective["revision"] == objective_revision["revision"]
    assert objective["status"] == objective_revision["status"]
    assert objective["completion_policy"] == objective_revision["completion_policy"]
    assert objective["boundary_ref"] == objective_revision["boundary_ref"]
    assert (
        objective["constitutional_constraints"]
        == objective_revision["constitutional_constraints"]
    )
    # Every predicate is copied whole, so a reader can judge the Objective on its own terms.
    predicate = objective["target_predicates"][0]
    for field in ("subject", "operator", "expected_value", "criticality"):
        assert field in predicate, field


def test_a_boot_document_without_an_objective_revision_reports_it_unobserved(
    tmp_path: Path,
) -> None:
    recorded = tmp_path / "argv.json"
    stub = _recording_stub(tmp_path, recorded)

    completed = _run_adapter(
        manosube_bin=str(stub),
        store_root=str(tmp_path),
        project_id="PRJ-ANY",
        project_binding_id="PROJBIND-ANY",
    )

    assert completed.returncode == 0, completed.stderr
    objective = json.loads(completed.stdout)["objective"]
    # The stub's document carries no objective_revision. Nothing is invented for it.
    assert set(objective.values()) == {"UNOBSERVED"}


# --------------------------------------------------------------------------------------
# Acceptance guide item 4: the published version is stated once, in agreeing places
# --------------------------------------------------------------------------------------

PLUGIN_MANIFEST = (
    REPOSITORY_ROOT / "integrations" / "claude-code" / ".claude-plugin" / "plugin.json"
)
PLUGIN_README = REPOSITORY_ROOT / "integrations" / "claude-code" / "README.md"


MARKETPLACE_MANIFEST = REPOSITORY_ROOT / ".claude-plugin" / "marketplace.json"
PLUGIN_ICON = (
    REPOSITORY_ROOT / "integrations" / "claude-code" / ".claude-plugin" / "icon.png"
)


def test_the_listing_fields_are_set_and_agree_across_the_manifests() -> None:
    """Issue #126: the directory reads the listing from plugin.json and the README.

    The public display name, the short description and the icon are therefore part of
    the distribution, not something typed into the portal. `name` stays `manosube`
    because the skill's command prefix comes from it, while `displayName` carries the
    public name -- the manifest reference states that displayName is shown in place of
    name and is not used for namespacing.
    """
    manifest = json.loads(PLUGIN_MANIFEST.read_text(encoding="utf-8"))
    marketplace = json.loads(MARKETPLACE_MANIFEST.read_text(encoding="utf-8"))
    entry = marketplace["plugins"][0]

    assert manifest["name"] == "manosube", "the skill prefix /manosube:resume depends on it"
    assert manifest["displayName"] == "MANOSUBE Agent Civilization OS"
    # Issue #126 requires the listing's own description to carry the positioning term.
    assert "AIエージェント自然循環統治カーネル" in manifest["description"]
    # A marketplace entry's displayName wins for a marketplace install, so it must agree.
    assert entry["name"] == manifest["name"], "the entry name is the install id"
    assert entry["displayName"] == manifest["displayName"]
    assert entry["description"] == manifest["description"]
    assert entry["version"] == manifest["version"]


#: The icon SHUKOU adopted for the directory listing, pinned by content digest in
#: ADOPT-126-DIRECTORY-LISTING-0.3.0 (Issue #126 comment 8062095803). The listing icon
#: is read once, when the plugin is first saved or submitted, so the artifact that goes
#: in must be the one that was approved -- not merely an icon of the right shape.
ADOPTED_ICON_SHA256 = "c6da1b4992fea7871d6ebb78243ac8fd042a6d44739ae095935c475529ef71c8"


def test_the_plugin_ships_a_listing_icon_within_the_directory_limits() -> None:
    """The icon is read once, when the plugin is first saved or submitted."""
    assert PLUGIN_ICON.is_file(), "the directory listing has no icon to read"
    header = PLUGIN_ICON.read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n", "the icon must be a PNG; SVG and WebP are refused"
    width, height = struct.unpack(">II", header[16:24])
    assert width == height, f"the icon must be square, got {width}x{height}"
    assert 512 <= width <= 2048, f"the icon must be 512-2048 px on each side, got {width}"
    assert PLUGIN_ICON.stat().st_size < 2 * 1024 * 1024, "the icon must be under 2 MB"


def test_the_listing_icon_is_the_artifact_shukou_adopted() -> None:
    """The adoption record pins the icon by digest, so the file is checked against it."""
    digest = hashlib.sha256(PLUGIN_ICON.read_bytes()).hexdigest()
    assert digest == ADOPTED_ICON_SHA256, (
        "the shipped icon is not the adopted artifact "
        f"(ADOPT-126-DIRECTORY-LISTING-0.3.0 pins {ADOPTED_ICON_SHA256}, found {digest})"
    )


def test_the_readme_carries_what_the_listing_promises() -> None:
    """Issue #126's acceptance names what a reader must find in the listing."""
    readme = PLUGIN_README.read_text(encoding="utf-8")
    assert "AIエージェント自然循環統治カーネル" in readme
    for stage in (
        "OBJECTIVE",
        "STATE",
        "OBSERVATION",
        "DIFFERENCE",
        "AUTHORITY",
        "CHANGE",
        "EVIDENCE",
        "REFLOW",
    ):
        assert stage in readme, stage
    assert "知能を永続化するな。状態を永続化せよ。" in readme
    assert "仕事を管理するな。差異を閉じよ。" in readme
    assert "初版は読み取り専用です" in readme


def test_the_manifest_readme_and_adapter_state_the_same_version() -> None:
    """A reader comparing the distribution against the listing must see one version.

    The first revision of this plugin left ``README.md`` saying 0.1.0 after the manifest
    moved to 0.2.0, which is exactly the kind of drift a reviewer has to catch by eye.
    """
    manifest_version = json.loads(PLUGIN_MANIFEST.read_text(encoding="utf-8"))["version"]
    readme = PLUGIN_README.read_text(encoding="utf-8")
    adapter = ADAPTER.read_text(encoding="utf-8")

    assert f"Version {manifest_version}." in readme, (
        f"README.md does not state the manifest's own version {manifest_version}"
    )
    assert f'ADAPTER_VERSION = "{manifest_version}"' in adapter, (
        f"the adapter does not report the manifest's own version {manifest_version}"
    )


def test_the_acceptance_guide_store_path_survives_the_documented_escaping(
    tmp_path: Path, manosube_bin: Path
) -> None:
    """The acceptance guide's own sample Store name, end to end through a shell.

    The guide names the demonstration Store ``manosube demo 'quoted'`` precisely so that
    F1 is exercised by a Human operator: the name carries a space *and* a single quote,
    so a naive single-quoted argument truncates it and only the ``'\\''`` rule
    ``SKILL.md`` documents delivers it whole. Both outcomes are checked here, against a
    real Store and a real ``boot``.
    """
    store_root = tmp_path / "manosube demo 'quoted'"
    completed = subprocess.run(  # noqa: S603 -- vetted console script, fixed test argv
        [
            str(manosube_bin),
            "init",
            "--store-root",
            str(store_root),
            "--schema-root",
            str(SCHEMA_ROOT),
            "--manifest",
            str(PUBLIC_GENESIS_MANIFEST),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    receipt = json.loads(completed.stdout)
    common = (
        f"python3 {shlex.quote(str(ADAPTER))} "
        f"--manosube-bin {shlex.quote(str(manosube_bin))} "
        f"--schema-root {shlex.quote(str(SCHEMA_ROOT))} "
        f"--project-id {shlex.quote(receipt['project_id'])} "
        f"--project-binding-id {shlex.quote(receipt['project_binding_id'])}"
    )

    # The documented rule: close the quoted run, add '\'', reopen it.
    documented = "'" + str(store_root).replace("'", "'\\''") + "'"
    escaped = subprocess.run(  # noqa: S603 -- the Skill's own documented command shape
        ["/bin/sh", "-c", f"{common} --store-root {documented}"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert escaped.returncode == 0, escaped.stderr
    projection = json.loads(escaped.stdout)
    assert projection["observation_points"]["project_id"] == receipt["project_id"]
    assert projection["objective"]["statement"] != "UNOBSERVED"

    # Naive single quoting drops the inner quotes, and the existing CLI refuses the
    # resulting path rather than silently reading some other Store.
    naive = subprocess.run(  # noqa: S603 -- the mistake this rule exists to prevent
        ["/bin/sh", "-c", f"{common} --store-root '{store_root}'"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert naive.returncode != 0
    assert naive.stdout == ""
    refusal = json.loads(naive.stderr)
    assert refusal["error"] == "CLIInvalidRootError"
    assert "quoted" in refusal["message"]
    assert "'quoted'" not in refusal["message"]
