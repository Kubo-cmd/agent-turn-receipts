from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_turn_receipts import (
    PHASES,
    TurnReceiptError,
    __version__,
    build_turn_plan,
    build_turn_receipt,
    objective_digest,
    turn_committed,
    validate_turn_plan,
    validate_turn_receipt,
)
from agent_turn_receipts.__main__ import main


def test_version_011() -> None:
    assert __version__ == "0.1.1"


def test_empty_objective_rejected() -> None:
    with pytest.raises(TurnReceiptError, match="objective is required"):
        objective_digest("   ")


def test_bad_token_rejected() -> None:
    with pytest.raises(TurnReceiptError, match="invalid run_id"):
        build_turn_plan(
            run_id="??",
            workflow="wf",
            objective_sha256=objective_digest("obj"),
            authority_sha256="a" * 64,
        )


def test_bad_digest_rejected() -> None:
    with pytest.raises(TurnReceiptError, match="invalid authority_sha256"):
        build_turn_plan(
            run_id="run-1",
            workflow="wf",
            objective_sha256=objective_digest("obj"),
            authority_sha256="not-a-digest",
        )


def test_plan_not_object_rejected() -> None:
    with pytest.raises(TurnReceiptError, match="plan must be an object"):
        validate_turn_plan([])  # type: ignore[arg-type]


def test_plan_extra_field_rejected() -> None:
    plan = build_turn_plan(
        run_id="run-1",
        workflow="wf",
        objective_sha256=objective_digest("obj"),
        authority_sha256="b" * 64,
    )
    plan["dispatch"] = True
    with pytest.raises(TurnReceiptError, match="fields do not match"):
        validate_turn_plan(plan)


def test_receipt_not_object_rejected() -> None:
    plan = build_turn_plan(
        run_id="run-1",
        workflow="wf",
        objective_sha256=objective_digest("obj"),
        authority_sha256="c" * 64,
    )
    with pytest.raises(TurnReceiptError, match="receipt must be an object"):
        validate_turn_receipt(plan, "nope")  # type: ignore[arg-type]


def test_run_mismatch_rejected() -> None:
    plan = build_turn_plan(
        run_id="run-1",
        workflow="wf",
        objective_sha256=objective_digest("obj"),
        authority_sha256="d" * 64,
    )
    receipt = build_turn_receipt(plan, completed_phases=["execute", "result"])
    receipt["run_id"] = "run-other"
    with pytest.raises(TurnReceiptError, match="run mismatch"):
        validate_turn_receipt(plan, receipt)


def test_invalid_result_kind_rejected() -> None:
    plan = build_turn_plan(
        run_id="run-1",
        workflow="wf",
        objective_sha256=objective_digest("obj"),
        authority_sha256="e" * 64,
    )
    with pytest.raises(TurnReceiptError, match="invalid result_kind"):
        build_turn_receipt(plan, completed_phases=["execute"], result_kind="maybe")


def test_phases_not_array_rejected() -> None:
    plan = build_turn_plan(
        run_id="run-1",
        workflow="wf",
        objective_sha256=objective_digest("obj"),
        authority_sha256="f" * 64,
    )
    with pytest.raises(TurnReceiptError, match="completed_phases must be an array"):
        build_turn_receipt(plan, completed_phases="execute")  # type: ignore[arg-type]


def test_verified_conflict_rejected() -> None:
    plan = build_turn_plan(
        run_id="run-1",
        workflow="wf",
        objective_sha256=objective_digest("obj"),
        authority_sha256="1" * 64,
    )
    receipt = build_turn_receipt(plan, completed_phases=["execute", "result"])
    receipt["verified"] = True
    with pytest.raises(TurnReceiptError, match="verified conflicts"):
        validate_turn_receipt(plan, receipt)


def test_success_without_result_rejected() -> None:
    plan = build_turn_plan(
        run_id="run-1",
        workflow="wf",
        objective_sha256=objective_digest("obj"),
        authority_sha256="2" * 64,
    )
    with pytest.raises(TurnReceiptError, match="success requires a typed result"):
        build_turn_receipt(plan, completed_phases=["execute"], result_kind="success")


def test_validation_failure_without_validate_rejected() -> None:
    plan = build_turn_plan(
        run_id="run-1",
        workflow="wf",
        objective_sha256=objective_digest("obj"),
        authority_sha256="3" * 64,
    )
    with pytest.raises(TurnReceiptError, match="failure classification contradicts"):
        build_turn_receipt(
            plan,
            completed_phases=["execute", "result"],
            result_kind="validation_failure",
        )


def test_builder_full_commit() -> None:
    plan = build_turn_plan(
        run_id="run-1",
        workflow="wf",
        objective_sha256=objective_digest("obj"),
        authority_sha256="4" * 64,
    )
    receipt = build_turn_receipt(plan, completed_phases=list(PHASES))
    assert turn_committed(plan, receipt) is True


def test_cli_help_and_unknown(capsys) -> None:
    assert main(["--help"]) == 0
    assert main(["wat"]) == 2
    err = capsys.readouterr().err
    assert "unknown command" in err


def test_cli_plan_and_validate(tmp_path: Path, capsys) -> None:
    assert main([
        "plan",
        "--run-id", "run-9",
        "--workflow", "wf",
        "--objective", "do the thing",
        "--authority", "a" * 64,
    ]) == 0
    plan = json.loads(capsys.readouterr().out)
    plan_path = tmp_path / "plan.json"
    rec_path = tmp_path / "receipt.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    rec_path.write_text(json.dumps(build_turn_receipt(plan, completed_phases=list(PHASES))), encoding="utf-8")
    assert main(["validate", str(plan_path), str(rec_path)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["committed"] is True
    assert main(["validate", str(plan_path)]) == 2
