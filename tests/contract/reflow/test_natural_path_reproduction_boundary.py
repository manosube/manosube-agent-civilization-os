"""Issue #128 stage 2c: the boundary through which natural-path (E4) Evidence reaches a Closure
Evaluation, a Sufficiency evaluation, a terminal reason and a commit.

Only the canonical Reflow (``reflow.route``) builds the reproductions -- through the Runtime handoff,
in REPRODUCE mode -- and only it passes them to the internal evaluation paths and the internal
committer. No public entry takes them: not as a parameter, not as a request field."""

from __future__ import annotations

import ast
import inspect
from pathlib import Path

from manosube_agent_civilization.evidence import engine as evidence_engine, sufficiency
from manosube_agent_civilization.reflow import closure, commit, route

PACKAGE = Path(route.__file__).resolve().parents[1]


def _callers(name: str) -> set[str]:
    """Every shipped module (path relative to the package) holding a call to *name*."""

    found: set[str] = set()
    for path in PACKAGE.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                called = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
                if called == name:
                    found.add(path.relative_to(PACKAGE).as_posix())
    return found


def test_only_the_canonical_reflow_builds_reproductions() -> None:
    assert _callers("_NaturalPathReproductions") == {"reflow/route.py"}


def test_only_the_canonical_reflow_calls_the_internal_evaluation_and_committer() -> None:
    assert _callers("_evaluate_closure") == {"reflow/closure.py", "reflow/route.py"}
    assert _callers("_commit_reproduced_reflow") == {"reflow/route.py"}
    assert _callers("_commit_reopen") == {"reflow/route.py"}
    assert _callers("_evaluate_sufficiency") == {
        "evidence/sufficiency.py",
        "reflow/closure.py",
        "reflow/route.py",
    }
    assert _callers("_resolve_terminal_reason_evidence") == {
        "evidence/engine.py",
        "reflow/closure.py",
        "reflow/route.py",
    }


def test_no_public_entry_takes_a_reproduction() -> None:
    for public in (
        closure.evaluate_closure,
        sufficiency.evaluate_sufficiency,
        evidence_engine.resolve_terminal_reason_evidence,
        evidence_engine.derive_evidence,
        commit.commit_reflow,
        route.reflow,
    ):
        parameters = inspect.signature(public).parameters
        assert not any("natural_path" in name for name in parameters), public.__name__
    # nor as a request field: the Closure Evaluation request contract is closed
    assert not any("natural_path" in key for key in closure.REQUEST_KEYS)


def test_reflow_reaches_runtime_only_for_the_e4_reproduction() -> None:
    """Option A (Issue #128): Reflow depends on Runtime for the E4 reproduction and nothing else."""

    for module in (closure, commit, route):
        tree = ast.parse(inspect.getsource(module))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                owner = node.name
                for sub in ast.walk(node):
                    if isinstance(sub, ast.ImportFrom) and (sub.module or "").startswith(
                        "manosube_agent_civilization.runtime"
                    ):
                        assert (module, owner) == (route, "_natural_path_reproductions")
                        assert sub.module in {
                            "manosube_agent_civilization.runtime.errors",
                            "manosube_agent_civilization.runtime.natural_path_handoff",
                        }
        top_level = [
            n
            for n in tree.body
            if isinstance(n, (ast.Import, ast.ImportFrom))
            and any(
                (getattr(n, "module", None) or alias.name).startswith(
                    "manosube_agent_civilization.runtime"
                )
                for alias in n.names
            )
        ]
        assert not top_level, module.__name__
    assert "mode=REPRODUCE" in inspect.getsource(route._natural_path_reproductions)
