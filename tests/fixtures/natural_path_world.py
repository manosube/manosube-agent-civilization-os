"""A fictional natural-path world (Issue #128): a launcher and a runner under one Human-signed natural
path declaration, and the two Kernel-observed records -- launch and execution -- of one run.

Shared by the Runtime natural-path handoff tests and the Reflow tests that re-derive E4 through it.
Every record is committed into the given Store under the given Project; nothing names a real system.
"""

from __future__ import annotations

import json
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from tests.evidence_helpers import RECORDED_AT, change_free_verification_evidence_request
from tests.fixtures.product_binding import human_authority_signing_key
from tests.fixtures.runtime_world import (
    boundary_for,
    canonical_signing_private_key,
    commit_records,
    commit_target_identity,
)

from manosube_agent_civilization.evidence import natural_path as NP
from manosube_agent_civilization.runtime import natural_path_declaration as N
from manosube_agent_civilization.runtime.engine import derive_runtime_observation_envelope
from manosube_agent_civilization.runtime.identity import (
    runtime_observation_boundary_fingerprint,
    runtime_observation_request_identity,
    runtime_observed_content_fingerprint,
    runtime_target_fingerprint,
)

LAUNCH_AT, START_AT, END_AT = "2026-08-30T09:00:00Z", "2026-08-30T09:00:05Z", "2026-08-30T09:40:00Z"
LAUNCH_SEEN, EXEC_SEEN = "2026-08-30T09:50:00Z", RECORDED_AT  # the Kernel's own observations
DECLARED = "2026-08-01T00:00:00Z"


def signing_key(seed: int) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(bytes([seed]) * 32)


LAUNCHER, RUNNER = signing_key(21), signing_key(22)


def public_key(priv: Ed25519PrivateKey, key_id: str) -> dict[str, Any]:
    raw = priv.public_key().public_bytes(encoding=Encoding.Raw, format=PublicFormat.Raw)
    return {"algorithm": "ed25519", "key_id": key_id, "public_key": raw.hex()}


def natural_path_world(store: Any, project_id: str, binding_id: str, authority: dict[str, Any]) -> dict[str, Any]:
    """Commit the launcher and runner deployments and the natural path declaration; return the world."""

    w: dict[str, Any] = {
        "store": store,
        "project_id": project_id,
        "binding_id": binding_id,
        "authority": dict(authority),
    }
    w["launcher_target"] = commit_target_identity(
        store, project_id, binding_id, w["authority"],
        deployment_id="example-scheduler", instance_identity="scheduler-1", declared_at=DECLARED,
    )
    w["runner_target"] = commit_target_identity(
        store, project_id, binding_id, w["authority"],
        deployment_id="example-runner", instance_identity="runner-1", declared_at=DECLARED,
    )
    w["npd"] = commit_npd(w)
    return w


def _dep_ref(w: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
    dep = w["store"].resolve_record(
        w["project_id"], "runtime_deployment_declaration", target["deployment_declaration_ref"]["id"]
    )
    return {
        "id": dep["runtime_deployment_declaration_id"],
        "semantic_fingerprint": dep["runtime_deployment_declaration_semantic_fingerprint"],
        "generation": dep["generation"],
    }


def npd_body(
    w: dict[str, Any],
    *,
    generation: int = 0,
    predecessor: dict[str, Any] | None = None,
    declared_at: str = DECLARED,
) -> dict[str, Any]:
    d: dict[str, Any] = {
        "schema_version": "0.1",
        "project_id": w["project_id"],
        "project_binding_ref": {"kind": "project_binding", "id": w["binding_id"]},
        "runtime_id": "runtime:example-nightly",
        "launcher": {
            "deployment_declaration": _dep_ref(w, w["launcher_target"]),
            "signing_key": public_key(LAUNCHER, "KEY-EXAMPLE-LAUNCHER"),
        },
        "runner": {
            "deployment_declaration": _dep_ref(w, w["runner_target"]),
            "signing_key": public_key(RUNNER, "KEY-EXAMPLE-RUNNER"),
        },
        "launch_path_ids": ["launch:example-nightly-timer"],
        "key_custody": {
            "launcher": "scheduler service only",
            "runner": "runner service only",
            "signs_only_registered_launches": True,
        },
        "freshness": {"max_run_age_seconds": 129600, "max_fetch_age_seconds": 7200},
        "human_authority_ref": w["authority"],
        "status": "ACTIVE",
        "declared_at": declared_at,
        "valid_from": "2026-01-01T00:00:00Z",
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
    d["signature"] = {
        "algorithm": "ed25519",
        "key_id": str(human_authority_signing_key()["key_id"]),
        "value": canonical_signing_private_key()
        .sign(N.natural_path_declaration_signing_payload(d))
        .hex(),
    }
    return d


def commit_npd(w: dict[str, Any], **kw: Any) -> dict[str, Any]:
    d = npd_body(w, **kw)
    N.commit_natural_path_declaration(w["store"], w["project_id"], d, committed_at="2026-08-01T01:00:00Z")
    return d


def _envelope(
    w: dict[str, Any],
    target: dict[str, Any],
    body: dict[str, Any],
    seen: str,
    signer: Ed25519PrivateKey | None,
    key_id: str,
    tx: str,
) -> dict[str, Any]:
    fields = dict(body)
    if signer is not None:
        fields["signature"] = {
            "algorithm": "ed25519",
            "key_id": key_id,
            "value": signer.sign(NP.record_signing_payload(fields)).hex(),
        }
    boundary = boundary_for(permitted_fields=sorted(fields))
    tfp, bfp = runtime_target_fingerprint(target), runtime_observation_boundary_fingerprint(boundary)
    env = derive_runtime_observation_envelope(
        project_id=w["project_id"],
        target_identity=target,
        target_fingerprint=tfp,
        boundary=boundary,
        boundary_fingerprint=bfp,
        observation_request_identity=runtime_observation_request_identity(tfp, bfp, seen),
        observed_at=seen,
        observation_outcome="OBSERVED",
        observed_fields=fields,
        observed_content_fingerprint=runtime_observed_content_fingerprint(fields),
        adapter_identity={"adapter_kind": "example", "adapter_version": "1"},
        human_authority_ref=w["authority"],
    )
    commit_records(
        w["store"],
        w["project_id"],
        w["store"].load_current(w["project_id"]),
        tx,
        [("runtime_observation_envelope", env["runtime_observation_envelope_id"], env)],
    )
    return env


def run_records(
    w: dict[str, Any],
    *,
    launch_signer: Ed25519PrivateKey | None = LAUNCHER,
    result: str = "SUCCEEDED",
    npd: dict[str, Any] | None = None,
    tag: str = "1",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Commit the launch and execution records of one run, as the Kernel observed them."""

    npd = npd or w["npd"]
    common = {
        "runtime_id": "runtime:example-nightly",
        "run_id": "run-0001",
        "natural_path_declaration_id": npd["natural_path_declaration_id"],
        "natural_path_declaration_generation": npd["generation"],
    }
    launch = _envelope(
        w,
        w["launcher_target"],
        {
            "record_kind": "launch",
            "issuer_id": "KEY-EXAMPLE-LAUNCHER",
            "launch_path_id": "launch:example-nightly-timer",
            "launched_at": LAUNCH_AT,
            **common,
        },
        LAUNCH_SEEN,
        launch_signer,
        "KEY-EXAMPLE-LAUNCHER",
        f"TX-NP-LAUNCH-{tag}",
    )
    execution = _envelope(
        w,
        w["runner_target"],
        {
            "record_kind": "execution",
            "issuer_id": "KEY-EXAMPLE-RUNNER",
            "started_at": START_AT,
            "ended_at": END_AT,
            "effective_code_ref": "git:" + "a" * 40,
            "effective_config_ref": "sha256:" + "3" * 64,
            "result": result,
            **common,
        },
        EXEC_SEEN,
        RUNNER,
        "KEY-EXAMPLE-RUNNER",
        f"TX-NP-EXEC-{tag}",
    )
    return launch, execution


def natural_path_ref(
    w: dict[str, Any], launch: dict[str, Any], execution: dict[str, Any], npd: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {
        "natural_path_declaration_id": (npd or w["npd"])["natural_path_declaration_id"],
        "launch_envelope_id": launch["runtime_observation_envelope_id"],
        "execution_envelope_id": execution["runtime_observation_envelope_id"],
    }


def natural_path_request(
    w: dict[str, Any],
    launch: dict[str, Any],
    execution: dict[str, Any],
    npd: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The default fixture Evidence request, re-projected into *w*'s Project, as a natural-path one."""

    raw = change_free_verification_evidence_request(provenance=None, recorded_at=EXEC_SEEN)
    req = json.loads(json.dumps(raw).replace("PRJ-0001", w["project_id"]))
    req["natural_path_ref"] = natural_path_ref(w, launch, execution, npd)
    return req
