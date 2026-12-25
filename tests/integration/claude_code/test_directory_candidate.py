"""Contract tests for the script-free Claude Directory bundle (Issue #126)."""

import hashlib
import json
from pathlib import Path
import shlex
import subprocess

import pytest
from tests.integration.claude_code.test_resume_adapter import (
    ADOPTED_ICON_SHA256,
    PUBLIC_GENESIS_MANIFEST,
    REPOSITORY_ROOT,
    SCHEMA_ROOT,
    _canonical_indicators,
    _initialized_store,
    manosube_bin as manosube_bin,
)


def test_directory_candidate_is_a_separate_script_free_bundle() -> None:
    candidate = REPOSITORY_ROOT / "integrations" / "claude-code-directory"
    files = {path.relative_to(candidate).as_posix() for path in candidate.rglob("*") if path.is_file()}
    assert files == {
        ".claude-plugin/icon.png",
        ".claude-plugin/plugin.json",
        "README.md",
        "skills/resume/SKILL.md",
    }
    manifest = json.loads((candidate / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "manosube"
    assert manifest["displayName"] == "MANOSUBE Agent Civilization OS"
    readme = (candidate / "README.md").read_text(encoding="utf-8")
    assert f"Version {manifest['version']}." in readme
    assert not ({"hooks", "mcpServers", "commands"} & manifest.keys())
    assert hashlib.sha256((candidate / manifest["icon"]).read_bytes()).hexdigest() == (
        ADOPTED_ICON_SHA256
    )
    marketplace = json.loads(
        (REPOSITORY_ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8")
    )
    entry = next(plugin for plugin in marketplace["plugins"] if plugin["name"] == "manosube")
    assert entry["source"] == "./integrations/claude-code"
    skill = (candidate / "skills/resume/SKILL.md").read_text(encoding="utf-8")
    frontmatter = skill.split("---", 2)[1]
    assert "name: resume\n" in frontmatter
    assert "disable-model-invocation: true\n" in frontmatter
    assert "allowed-tools" not in frontmatter


@pytest.mark.parametrize("wrong_binding", [False, True], ids=["restore", "refuse"])
def test_directory_skill_calls_boot_directly_from_store_parent(
    tmp_path: Path, manosube_bin: Path, wrong_binding: bool
) -> None:
    store_root, project_id, binding_id = _initialized_store(
        tmp_path, manosube_bin, PUBLIC_GENESIS_MANIFEST, name="store with 'quote'"
    )
    before = _canonical_indicators(store_root, project_id)
    requested_binding = binding_id[:-1] + ("1" if binding_id[-1] == "0" else "0")
    skill = (
        REPOSITORY_ROOT / "integrations" / "claude-code-directory" / "skills/resume/SKILL.md"
    ).read_text(encoding="utf-8")
    command = skill.split("```sh\n", 1)[1].split("\n```", 1)[0]
    values = {
        "MANOSUBE_BIN": str(manosube_bin),
        "STORE_ROOT": str(store_root),
        "SCHEMA_ROOT": str(SCHEMA_ROOT),
        "PROJECT_ID": project_id,
        "PROJECT_BINDING_ID": requested_binding if wrong_binding else binding_id,
    }
    for key, value in values.items():
        command = command.replace(f"'<{key}>'", shlex.quote(value))
    result = subprocess.run(  # noqa: S603 -- documented template and quoted isolated test paths
        ["/bin/sh", "-c", command], cwd=tmp_path, capture_output=True, text=True, check=False
    )
    after = _canonical_indicators(store_root, project_id)
    for key in ("state_revision", "semantic_fingerprint", "state_transition_lines"):
        assert after[key] == before[key]

    if wrong_binding:
        assert result.returncode == 1
        assert json.loads(result.stderr)["error"] == "BootNotFoundError"
        assert result.stdout == ""
        return

    assert result.returncode == 0, result.stderr
    document = json.loads(result.stdout)
    assert document["project_id"] == project_id
    assert document["project_binding_id"] == binding_id
    assert document["current_state"]["state_revision"] == 0
    assert document["current_state"]["semantic_fingerprint"] == before["semantic_fingerprint"]
    assert after["coordination_ledger_lines"] == before["coordination_ledger_lines"] + 2
