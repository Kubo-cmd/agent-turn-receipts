from __future__ import annotations

import copy
from hashlib import sha256

import pytest

from agent_turn_receipts import (
    PHASES,
    RECEIPT_SCHEMA,
    TurnReceiptError,
    build_turn_plan,
    next_phase,
    objective_digest,
    recovery_required,
    turn_committed,
    validate_turn_plan,
    validate_turn_receipt,
)


@pytest.fixture
def plan() -> dict:
    return build_turn_plan(
        run_id="run-37",
        workflow="langgraph-kanban",
        objective_sha256=objective_digest("bounded local adaptation"),
        authority_sha256=sha256(b"existing-authority").hexdigest(),
    )


def receipt(plan: dict, phases: list[str], **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "schema_version": RECEIPT_SCHEMA,
        "plan_sha256": plan["plan_sha256"],
        "run_id": plan["run_id"],
        "result_kind": "success",
        "completed_phases": phases,
        "state_written": "writeback" in phases,
        "verified": "verify" in phases,
    }
    payload.update(overrides)
    return payload


def test_plan_round_trip_and_objective_is_not_retained(plan) -> None:
    assert validate_turn_plan(plan) == plan
    assert "bounded local adaptation" not in str(plan)


def test_ordered_prefix_returns_next_phase(plan) -> None:
    rec = receipt(plan, ["execute", "result", "validate"])
    assert next_phase(plan, rec) == "writeback"
    assert turn_committed(plan, rec) is False
    assert recovery_required(plan, rec) is False


def test_full_receipt_is_committed(plan) -> None:
    rec = receipt(plan, list(PHASES))
    assert turn_committed(plan, rec) is True
    assert next_phase(plan, rec) is None


def test_written_unverified_requires_recovery(plan) -> None:
    rec = receipt(plan, ["execute", "result", "validate", "writeback"])
    assert recovery_required(plan, rec) is True
    assert turn_committed(plan, rec) is False


def test_skipped_phase_is_rejected(plan) -> None:
    with pytest.raises(TurnReceiptError, match="ordered prefix"):
        validate_turn_receipt(plan, receipt(plan, ["execute", "validate"]))


def test_cross_plan_replay_is_rejected(plan) -> None:
    other = build_turn_plan(
        run_id="run-38",
        workflow="langgraph-kanban",
        objective_sha256=plan["objective_sha256"],
        authority_sha256=plan["authority_sha256"],
    )
    with pytest.raises(TurnReceiptError, match="plan digest mismatch"):
        validate_turn_receipt(other, receipt(plan, ["execute", "result"]))


def test_mutated_plan_is_rejected(plan) -> None:
    changed = copy.deepcopy(plan)
    changed["workflow"] = "other-workflow"
    with pytest.raises(TurnReceiptError, match="plan digest mismatch"):
        validate_turn_plan(changed)


def test_marker_phase_conflict_is_rejected(plan) -> None:
    with pytest.raises(TurnReceiptError, match="state_written conflicts"):
        validate_turn_receipt(
            plan,
            receipt(plan, ["execute", "result", "validate"], state_written=True),
        )


def test_non_success_cannot_claim_durable_completion(plan) -> None:
    with pytest.raises(TurnReceiptError, match="non-success"):
        validate_turn_receipt(
            plan,
            receipt(
                plan,
                ["execute", "result", "validate", "writeback"],
                result_kind="blocked",
            ),
        )


def test_failure_is_terminal_and_no_spend_authority_exists(plan) -> None:
    rec = receipt(
        plan,
        ["execute", "result"],
        result_kind="user_action",
        state_written=False,
        verified=False,
    )
    assert next_phase(plan, rec) is None
    assert "quota" not in rec
    assert "scheduler" not in rec


def test_extension_fields_fail_closed(plan) -> None:
    rec = receipt(plan, ["execute", "result"])
    rec["dispatch"] = True
    with pytest.raises(TurnReceiptError, match="fields do not match"):
        validate_turn_receipt(plan, rec)
