"""Backend placement follows the resolved repository boundary, never the caller's cwd."""

from pathlib import Path

import pytest
from tests.state_helpers import SCHEMA_ROOT

from manosube_agent_civilization.store import FileStateStore
from manosube_agent_civilization.store.errors import BoundaryError


@pytest.mark.parametrize("marker", ["directory", "file", "archive"])
@pytest.mark.parametrize("cwd_kind", ["repository", "nested", "parent", "elsewhere"])
def test_internal_store_is_refused_from_every_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, marker: str, cwd_kind: str
) -> None:
    repository = tmp_path / "repository"
    schema = repository / "01_SCHEMA"
    schema.mkdir(parents=True)
    (repository / "00_KERNEL").mkdir()
    if marker == "directory":
        (repository / ".git").mkdir()
    elif marker == "file":
        (repository / ".git").write_text("gitdir: /unused/worktree/metadata\n")
    directories = {
        "repository": repository,
        "nested": repository / "nested",
        "parent": tmp_path,
        "elsewhere": tmp_path / "elsewhere",
    }
    cwd = directories[cwd_kind]
    cwd.mkdir(exist_ok=True)
    monkeypatch.chdir(cwd)
    backend = repository / "uncreated" / "backend"
    with pytest.raises(BoundaryError, match="outside the repository"):
        FileStateStore(backend, schema_root=schema)
    assert not backend.parent.exists()
    with pytest.raises(BoundaryError, match="outside the repository"):
        FileStateStore(repository, schema_root=schema)


@pytest.mark.parametrize("marker", ["directory", "file"])
def test_store_inside_another_checkout_is_refused(
    tmp_path: Path, marker: str
) -> None:
    repository = tmp_path / "other-project"
    repository.mkdir()
    if marker == "directory":
        (repository / ".git").mkdir()
    else:
        (repository / ".git").write_text("gitdir: /unused/submodule/metadata\n")
    backend = repository / "backend"
    with pytest.raises(BoundaryError, match="outside the repository"):
        FileStateStore(backend, schema_root=SCHEMA_ROOT)
    assert not backend.exists()


def test_external_store_can_be_below_the_callers_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend = tmp_path / "backend"
    monkeypatch.chdir(tmp_path)
    assert FileStateStore(backend, schema_root=SCHEMA_ROOT).root == backend
    # Relative paths still resolve against cwd; no adapter changes their meaning.
    assert FileStateStore(Path("backend"), schema_root=SCHEMA_ROOT).root == backend


def test_symlinked_parent_cannot_hide_a_repository(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = tmp_path / "repository"
    repository.mkdir()
    (repository / ".git").mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(repository, target_is_directory=True)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(BoundaryError, match="outside the repository"):
        FileStateStore(alias / "uncreated" / "backend", schema_root=SCHEMA_ROOT)
    assert not (repository / "uncreated").exists()


def test_direct_symlink_backend_is_refused_before_creation(tmp_path: Path) -> None:
    alias = tmp_path / "alias"
    target = tmp_path / "uncreated"
    alias.symlink_to(target, target_is_directory=True)
    with pytest.raises(BoundaryError, match="symlink backend root"):
        FileStateStore(alias, schema_root=SCHEMA_ROOT)
    assert not target.exists()
