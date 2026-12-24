"""Issue #128 stage 2a: the natural path declaration's chain, through the real Store and a fresh Boot,
and which generation was in force at an instant -- decided by Human-signed instants and the chain's
own order only (the Store's caller-supplied ``committed_at`` is never read for it)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pytest
from tests.fixtures.product_binding import human_authority_signing_key
from tests.fixtures.runtime_world import (
    bound,
    canonical_signing_private_key,
    foreign_trust_anchor_private_key,
)

from manosube_agent_civilization.boot import boot_project
from manosube_agent_civilization.runtime import natural_path_declaration as N
from manosube_agent_civilization.runtime.errors import RuntimeRequirementError


@pytest.fixture
def _world(tmp_path: Path) -> dict[str, Any]:
    store, ctx = bound(tmp_path)
    boot = boot_project(
        store, project_id=ctx["project_id"], project_binding_id=ctx["project_binding_id"]
    )
    return {
        "store": store,
        "project_id": ctx["project_id"],
        "binding_id": ctx["project_binding_id"],
        "authority": dict(boot.human_authority_ref),
    }


def _party(letter: str, gen: int) -> dict[str, Any]:
    pub = hashlib.sha256(letter.encode()).hexdigest()
    return {
        "deployment_declaration": {
            "id": "RUNTIME-DEPLOYMENT-DECLARATION-" + letter * 64,
            "semantic_fingerprint": "sha256:" + letter.lower() * 64,
            "generation": gen,
        },
        "signing_key": {"algorithm": "ed25519", "key_id": f"KEY-{letter}", "public_key": pub},
    }


def _npd(
    world: dict[str, Any],
    *,
    generation: int = 0,
    predecessor: dict[str, Any] | None = None,
    status: str = "ACTIVE",
    declared_at: str = "2026-03-01T00:00:00Z",
    signer: Any = None,
) -> dict[str, Any]:
    d: dict[str, Any] = {
        "schema_version": "0.1",
        "project_id": world["project_id"],
        "project_binding_ref": {"kind": "project_binding", "id": world["binding_id"]},
        "runtime_id": "runtime:example-nightly",
        "launcher": _party("A", 0),
        "runner": _party("B", 0),
        "launch_path_ids": ["launch:example-nightly-timer"],
        "key_custody": {
            "launcher": "scheduler service only",
            "runner": "runner service only",
            "signs_only_registered_launches": True,
        },
        "freshness": {"max_run_age_seconds": 129600, "max_fetch_age_seconds": 7200},
        "human_authority_ref": world["authority"],
        "status": status,
        "declared_at": declared_at,
        "valid_from": "2026-03-01T00:00:00Z",
        "valid_until": "2026-12-31T23:59:59Z",
        "generation": generation,
        "predecessor_ref": None
        if predecessor is None
        else {"kind": "natural_path_declaration", "id": predecessor["natural_path_declaration_id"]},
    }
    d["natural_path_declaration_id"] = N.natural_path_declaration_id(d)
    d["natural_path_declaration_semantic_fingerprint"] = (
        N.natural_path_declaration_semantic_fingerprint(d)
    )
    key = signer or canonical_signing_private_key()
    d["signature"] = {
        "algorithm": "ed25519",
        "key_id": str(human_authority_signing_key()["key_id"]),
        "value": key.sign(N.natural_path_declaration_signing_payload(d)).hex(),
    }
    return d


def _commit(world: dict[str, Any], d: dict[str, Any], at: str) -> dict[str, Any]:
    return N.commit_natural_path_declaration(
        world["store"], world["project_id"], d, committed_at=at
    )


def _in_force(world: dict[str, Any], d: dict[str, Any], t: str) -> tuple[str, str]:
    return N.in_force_at(
        world["store"],
        world["project_id"],
        N.NATURAL_PATH_DECLARATION_RECORD_KIND,
        "natural_path_declaration_id",
        d,
        t,
    )


def test_only_a_human_signed_declaration_moves_the_chain(_world: dict[str, Any]) -> None:
    with pytest.raises(RuntimeRequirementError, match="genuine Human Authority signature"):
        _commit(
            _world, _npd(_world, signer=foreign_trust_anchor_private_key()), "2026-03-01T01:00:00Z"
        )
    g0 = _npd(_world)
    assert _commit(_world, g0, "2026-03-01T01:00:00Z")["transition"] == "GENESIS"
    state = _world["store"].load_current(_world["project_id"])
    assert (
        N.current_natural_path_declaration_id(state, N.natural_path_chain_key(g0))
        == g0["natural_path_declaration_id"]
    )


def test_one_party_in_both_roles_is_refused(_world: dict[str, Any]) -> None:
    d = _npd(_world)
    d["runner"] = d["launcher"]
    with pytest.raises(RuntimeRequirementError):
        N.require_valid_natural_path_declaration(d)


def test_which_generation_was_in_force_is_decided_by_signed_instants_and_the_chain(
    _world: dict[str, Any],
) -> None:
    g0 = _npd(_world)
    _commit(_world, g0, "2026-03-01T01:00:00Z")
    assert _in_force(_world, g0, "2026-05-01T00:00:00Z") == (N.EFFECTIVE, "NO_SUCCESSOR")
    g1 = _npd(_world, generation=1, predecessor=g0, declared_at="2026-06-01T00:00:00Z")
    # committed with a committed_at long after its declared_at: the signed instant decides, not the Store's
    _commit(_world, g1, "2026-09-01T00:00:00Z")
    assert _in_force(_world, g0, "2026-05-31T23:59:59Z") == (N.EFFECTIVE, "BEFORE_ITS_SUCCESSOR")
    assert _in_force(_world, g0, "2026-06-01T00:00:01Z") == (N.NOT_EFFECTIVE, "SUCCEEDED")
    assert (
        _in_force(_world, g0, "2026-06-01T00:00:00Z")[0] == N.UNDETERMINED
    )  # on the boundary: held
    assert _in_force(_world, g1, "2026-07-01T00:00:00Z") == (N.EFFECTIVE, "NO_SUCCESSOR")
    assert _in_force(_world, g1, "2026-05-01T00:00:00Z") == (
        N.NOT_EFFECTIVE,
        "OUTSIDE_ITS_OWN_WINDOW",
    )
    g2 = _npd(
        _world, generation=2, predecessor=g1, status="REVOKED", declared_at="2026-08-01T00:00:00Z"
    )
    _commit(_world, g2, "2026-09-02T00:00:00Z")
    assert _in_force(_world, g1, "2026-08-02T00:00:00Z") == (
        N.NOT_EFFECTIVE,
        "SUCCEEDED",
    )  # revoked
    assert _in_force(_world, g2, "2026-08-02T00:00:00Z") == (N.NOT_EFFECTIVE, "NOT_ACTIVE")


def test_a_successor_declared_before_its_predecessor_or_an_unreadable_instant_is_held() -> None:
    rec = {
        "status": "ACTIVE",
        "declared_at": "2026-06-01T00:00:00Z",
        "valid_from": "2026-03-01T00:00:00Z",
        "valid_until": "2026-12-31T23:59:59Z",
    }
    assert N.effective_at(
        rec, {"declared_at": "2026-05-01T00:00:00Z"}, "2026-07-01T00:00:00Z", context="x"
    )[1] == ("SUCCESSOR_DECLARED_BEFORE_ITS_PREDECESSOR")
    assert N.effective_at(rec, None, "not a time", context="x")[0] == N.UNDETERMINED
    assert N.effective_at(rec, None, "2026-05-01T00:00:00Z", context="x") == (
        N.NOT_EFFECTIVE,
        "OUTSIDE_ITS_OWN_WINDOW",
    )


def test_a_signed_candidate_never_committed_proves_no_history(_world: dict[str, Any]) -> None:
    """Structural review on 3a45fb2: an ACTIVE, Human-signed declaration that was never committed."""
    g0 = _npd(_world)
    assert _in_force(_world, g0, "2026-05-01T00:00:00Z") == (
        N.UNDETERMINED,
        "CANDIDATE_NOT_COMMITTED",
    )
    _commit(_world, g0, "2026-03-01T01:00:00Z")
    altered = dict(g0, valid_until="2026-12-30T00:00:00Z")  # same id, different content
    assert _in_force(_world, altered, "2026-05-01T00:00:00Z") == (
        N.UNDETERMINED,
        "CANDIDATE_NOT_COMMITTED",
    )
    assert _in_force(_world, g0, "2026-05-01T00:00:00Z") == (N.EFFECTIVE, "NO_SUCCESSOR")
