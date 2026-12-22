"""Issue #128 stage 1: the natural-path predicate, on a fictional runtime and fixed records.

The three counterexamples the structural review named are here, each shown failing for its own reason:
a run started by hand and declared natural, an old run fetched again, another runtime's record reused.
A failed run is still a natural-path run.  And the predicate is not a deriver: it names no level, and
``DERIVABLE_LEVELS`` does not move in this stage."""

from __future__ import annotations

import copy
from datetime import timedelta
from typing import Any

import pytest

from manosube_agent_civilization.evidence import (
    DERIVABLE_LEVELS,
    EVIDENCE_LEVEL_SCALE,
    natural_path as NP,
)

AT = "2027-01-10T03:00:00+00:00"
DAY = timedelta(hours=36)

BINDING = {
    "runtime_id": "runtime:example-nightly",
    "execution_issuer_id": "issuer:example-runner",
    "launch_issuer_id": "issuer:example-scheduler",
    "launch_path_ids": ["launch:example-nightly-timer"],
    "allowed_source_ids": ["source:example-published-records"],
}


def _acq(sha: str, at: str = "2027-01-10T02:30:00+00:00") -> dict[str, Any]:
    return {
        "by_kernel": True,
        "source_id": "source:example-published-records",
        "fetched_at": at,
        "content_sha256_of_bytes": sha,
    }


def _records() -> dict[str, dict[str, Any]]:
    return {
        "launch": {
            "acquisition": _acq("sha256:" + "1" * 64),
            "content_sha256": "sha256:" + "1" * 64,
            "issuer_id": "issuer:example-scheduler",
            "runtime_id": "runtime:example-nightly",
            "run_id": "run-0001",
            "launch_path_id": "launch:example-nightly-timer",
            "launched_at": "2027-01-10T01:30:00+00:00",
        },
        "execution": {
            "acquisition": _acq("sha256:" + "2" * 64),
            "content_sha256": "sha256:" + "2" * 64,
            "issuer_id": "issuer:example-runner",
            "runtime_id": "runtime:example-nightly",
            "run_id": "run-0001",
            "started_at": "2027-01-10T01:30:05+00:00",
            "ended_at": "2027-01-10T01:55:00+00:00",
            "effective_code_ref": "git:" + "a" * 40,
            "effective_config_ref": "sha256:" + "3" * 64,
            "result": "SUCCEEDED",
        },
    }


def _check(
    records: dict[str, Any], binding: dict[str, Any] | None = None, at: str = AT
) -> dict[str, Any]:
    return NP.check_natural_path(
        binding=binding or BINDING,
        records=records,
        admitted_instant=at,
        max_run_age=DAY,
        max_fetch_age=timedelta(hours=2),
    )


def test_a_registered_launch_and_its_run_show_the_natural_path() -> None:
    got = _check(_records())
    assert got["predicate"] == NP.SHOWN and got["reasons"] == [] and got["run_id"] == "run-0001"
    assert (
        "evidence_level" in got["not_decided_here"] and "required_claims" in got["not_decided_here"]
    )


def test_a_failed_run_is_still_a_natural_path_run() -> None:
    r = _records()
    r["execution"]["result"] = "FAILED"
    got = _check(r)
    assert got["predicate"] == NP.SHOWN and got["result"] == "FAILED"


def test_counterexample_a_run_started_by_hand_and_declared_natural() -> None:
    """No launch record of the registered launcher for this run id: the run's own claim is not enough."""
    r = _records()
    del r["launch"]
    assert _check(r)["reasons"] == ["RECORD_MISSING:launch"]
    # the runner writes a launch record itself, naming the registered path: not the bound launcher
    r = _records()
    r["launch"]["issuer_id"] = "issuer:example-runner"
    assert "ISSUER_NOT_BOUND:launch" in _check(r)["reasons"]
    # the registered launcher launched ANOTHER run; this one was started by hand
    r = _records()
    r["launch"]["run_id"] = "run-0000"
    assert _check(r)["reasons"] == ["RUN_ID_MISMATCH"]
    # a launch path nobody registered (a manual trigger)
    r = _records()
    r["launch"]["launch_path_id"] = "launch:manual"
    assert _check(r)["reasons"] == ["LAUNCH_PATH_NOT_REGISTERED:launch"]


def test_counterexample_an_old_run_fetched_again() -> None:
    """Fresh fetch, old run: freshness is measured on the run's end too."""
    r = _records()
    r["launch"]["launched_at"] = "2027-01-01T01:30:00+00:00"
    r["execution"]["started_at"] = "2027-01-01T01:30:05+00:00"
    r["execution"]["ended_at"] = "2027-01-01T01:55:00+00:00"
    assert _check(r)["reasons"] == ["RUN_TOO_OLD"]
    r = _records()
    r["execution"]["acquisition"]["fetched_at"] = "2027-01-09T20:00:00+00:00"
    assert _check(r)["reasons"] == ["FETCH_TOO_OLD:execution"]


def test_counterexample_another_runtimes_record_reused() -> None:
    r = _records()
    r["execution"]["runtime_id"] = "runtime:example-other"
    assert _check(r)["reasons"] == ["OTHER_RUNTIME:execution"]


@pytest.mark.parametrize(
    "breaks,reason",
    [
        (
            lambda r: r["execution"]["acquisition"].update(by_kernel=False),
            "NOT_ACQUIRED_BY_THE_KERNEL:execution",
        ),
        (lambda r: r["execution"].pop("acquisition"), "NOT_ACQUIRED_BY_THE_KERNEL:execution"),
        (
            lambda r: r["launch"]["acquisition"].update(source_id="source:elsewhere"),
            "SOURCE_NOT_ALLOWED:launch",
        ),
        (
            lambda r: r["execution"]["acquisition"].update(
                content_sha256_of_bytes="sha256:" + "9" * 64
            ),
            "CONTENT_ADDRESS_MISMATCH:execution",
        ),
        (lambda r: r["execution"].update(issuer_id="issuer:someone"), "ISSUER_NOT_BOUND:execution"),
        (lambda r: r["execution"].update(run_id=""), "RUN_ID_MISSING:execution"),
        (lambda r: r["execution"].update(started_at="2027-01-10T01:00:00+00:00"), "ORDER_VIOLATED"),
        (lambda r: r["execution"].update(ended_at="not a time"), "TIME_MISSING:ended_at"),
        (lambda r: r["execution"].pop("effective_code_ref"), "EFFECTIVE_CODE_MISSING"),
        (lambda r: r["execution"].pop("effective_config_ref"), "EFFECTIVE_CONFIG_MISSING"),
        (lambda r: r["execution"].update(result="UNKNOWN"), "RESULT_MISSING"),
    ],
)
def test_every_item_fails_closed_with_its_own_reason(breaks: Any, reason: str) -> None:
    r = copy.deepcopy(_records())
    breaks(r)
    got = _check(r)
    assert got["predicate"] == NP.NOT_SHOWN and reason in got["reasons"]
    assert reason.split(":")[0] in NP.REASONS


def test_the_binding_must_name_two_distinct_bound_parties() -> None:
    b = dict(BINDING, launch_issuer_id="issuer:example-runner")
    r = _records()
    r["launch"]["issuer_id"] = "issuer:example-runner"
    assert "ISSUERS_NOT_DISTINCT" in _check(r, b)["reasons"]
    assert "BINDING_INCOMPLETE" in _check(_records(), dict(BINDING, launch_path_ids=[]))["reasons"]


def test_the_predicate_reads_no_clock() -> None:
    assert "TIME_MISSING:admitted_instant" in _check(_records(), at="")["reasons"]


def test_change_correspondence_is_a_separate_question() -> None:
    ex = _records()["execution"]
    assert NP.code_contains_change(ex, ["git:" + "a" * 40]) is True
    assert NP.code_contains_change(ex, ["git:" + "b" * 40]) is False
    assert NP.code_contains_change({}, ["git:" + "a" * 40]) is False


def test_stage_one_is_not_a_deriver_and_moves_no_level() -> None:
    """Exactly one deriver remains; this stage names no level and leaves DERIVABLE_LEVELS as it was."""
    assert frozenset({"E0", "E1"}) == DERIVABLE_LEVELS
    source = NP.__file__
    with open(source, encoding="utf-8") as fh:
        text = fh.read()
    body = text.split('"""', 2)[2]  # past the module docstring
    assert not any(f'"{lvl}"' in body for lvl in EVIDENCE_LEVEL_SCALE)
