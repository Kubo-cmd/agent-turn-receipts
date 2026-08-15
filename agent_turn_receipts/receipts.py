"""Pure, fail-closed transaction receipts for governed agent turns.

This module is an adapter, never an authority. It validates ordered progress and
binds receipts to an existing run, objective, and authority fingerprint. It does
not dispatch work, write state, spend quota, update schedules, or acquire leases.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from hashlib import sha256
from typing import Any

PLAN_SCHEMA = "lyta_turn_plan_v1"
RECEIPT_SCHEMA = "lyta_turn_receipt_v1"
PHASES = ("execute", "result", "validate", "writeback", "verify")
RESULT_KINDS = {
    "success",
    "blocked",
    "user_action",
    "host_failure",
    "validation_failure",
    "writeback_failure",
}
_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
_SHA256 = re.compile(r"[0-9a-f]{64}")


class TurnReceiptError(ValueError):
    """Raised when a plan or receipt violates the governed contract."""


def _require_token(value: Any, field: str) -> str:
    text = str(value or "").strip()
    if not _TOKEN.fullmatch(text):
        raise TurnReceiptError(f"invalid {field}")
    return text


def _require_digest(value: Any, field: str) -> str:
    text = str(value or "").strip().lower()
    if not _SHA256.fullmatch(text):
        raise TurnReceiptError(f"invalid {field}")
    return text


def _canonical_digest(payload: Mapping[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return sha256(encoded.encode("utf-8")).hexdigest()


def objective_digest(objective: str) -> str:
    """Hash a non-empty objective without retaining its potentially sensitive text."""
    text = str(objective or "").strip()
    if not text:
        raise TurnReceiptError("objective is required")
    return sha256(text.encode("utf-8")).hexdigest()


def build_turn_plan(
    *,
    run_id: str,
    workflow: str,
    objective_sha256: str,
    authority_sha256: str,
) -> dict[str, Any]:
    """Build a canonical immutable plan projection bound to existing authorities."""
    plan = {
        "schema_version": PLAN_SCHEMA,
        "run_id": _require_token(run_id, "run_id"),
        "workflow": _require_token(workflow, "workflow"),
        "objective_sha256": _require_digest(objective_sha256, "objective_sha256"),
        "authority_sha256": _require_digest(authority_sha256, "authority_sha256"),
        "phases": list(PHASES),
    }
    plan["plan_sha256"] = _canonical_digest(plan)
    return plan


def validate_turn_plan(plan: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize a plan; reject extension fields and stale hashes."""
    if not isinstance(plan, Mapping):
        raise TurnReceiptError("plan must be an object")
    expected = {
        "schema_version",
        "run_id",
        "workflow",
        "objective_sha256",
        "authority_sha256",
        "phases",
        "plan_sha256",
    }
    if set(plan) != expected:
        raise TurnReceiptError("plan fields do not match schema")
    rebuilt = build_turn_plan(
        run_id=plan.get("run_id", ""),
        workflow=plan.get("workflow", ""),
        objective_sha256=plan.get("objective_sha256", ""),
        authority_sha256=plan.get("authority_sha256", ""),
    )
    if list(plan.get("phases") or []) != list(PHASES):
        raise TurnReceiptError("plan phases do not match schema")
    if str(plan.get("schema_version")) != PLAN_SCHEMA:
        raise TurnReceiptError("unsupported plan schema")
    if str(plan.get("plan_sha256")) != rebuilt["plan_sha256"]:
        raise TurnReceiptError("plan digest mismatch")
    return rebuilt


def build_turn_receipt(
    plan: Mapping[str, Any],
    *,
    completed_phases: Sequence[str],
    result_kind: str = "success",
) -> dict[str, Any]:
    """Build a receipt bound to a validated plan. Markers follow completed phases."""
    canonical = validate_turn_plan(plan)
    if isinstance(completed_phases, (str, bytes)) or not isinstance(completed_phases, Sequence):
        raise TurnReceiptError("completed_phases must be an array")
    phases = [str(phase) for phase in completed_phases]
    receipt = {
        "schema_version": RECEIPT_SCHEMA,
        "plan_sha256": canonical["plan_sha256"],
        "run_id": canonical["run_id"],
        "result_kind": result_kind,
        "completed_phases": phases,
        "state_written": "writeback" in phases,
        "verified": "verify" in phases,
    }
    return validate_turn_receipt(canonical, receipt)


def _validate_prefix(phases: Any) -> list[str]:
    if isinstance(phases, (str, bytes)) or not isinstance(phases, Sequence):
        raise TurnReceiptError("completed_phases must be an array")
    normalized = [str(phase) for phase in phases]
    if normalized != list(PHASES[: len(normalized)]):
        raise TurnReceiptError("completed phases must be an ordered prefix")
    return normalized


def validate_turn_receipt(plan: Mapping[str, Any], receipt: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a receipt against a plan and return a normalized projection."""
    canonical_plan = validate_turn_plan(plan)
    if not isinstance(receipt, Mapping):
        raise TurnReceiptError("receipt must be an object")
    expected = {
        "schema_version",
        "plan_sha256",
        "run_id",
        "result_kind",
        "completed_phases",
        "state_written",
        "verified",
    }
    if set(receipt) != expected:
        raise TurnReceiptError("receipt fields do not match schema")
    if str(receipt.get("schema_version")) != RECEIPT_SCHEMA:
        raise TurnReceiptError("unsupported receipt schema")
    if str(receipt.get("plan_sha256")) != canonical_plan["plan_sha256"]:
        raise TurnReceiptError("receipt plan digest mismatch")
    if str(receipt.get("run_id")) != canonical_plan["run_id"]:
        raise TurnReceiptError("receipt run mismatch")

    result_kind = str(receipt.get("result_kind") or "")
    if result_kind not in RESULT_KINDS:
        raise TurnReceiptError("invalid result_kind")
    completed = _validate_prefix(receipt.get("completed_phases"))
    state_written = receipt.get("state_written")
    verified = receipt.get("verified")
    if not isinstance(state_written, bool) or not isinstance(verified, bool):
        raise TurnReceiptError("receipt markers must be booleans")
    if state_written != ("writeback" in completed):
        raise TurnReceiptError("state_written conflicts with completed phases")
    if verified != ("verify" in completed):
        raise TurnReceiptError("verified conflicts with completed phases")
    if result_kind != "success" and (state_written or verified):
        raise TurnReceiptError("non-success receipt cannot claim durable completion")
    if result_kind == "success" and "result" not in completed:
        raise TurnReceiptError("success requires a typed result")
    if result_kind in {"validation_failure", "writeback_failure"} and "validate" not in completed:
        raise TurnReceiptError("failure classification contradicts completed phases")

    return {
        "schema_version": RECEIPT_SCHEMA,
        "plan_sha256": canonical_plan["plan_sha256"],
        "run_id": canonical_plan["run_id"],
        "result_kind": result_kind,
        "completed_phases": completed,
        "state_written": state_written,
        "verified": verified,
    }


def next_phase(plan: Mapping[str, Any], receipt: Mapping[str, Any]) -> str | None:
    """Return the next eligible phase, or None for terminal/non-success receipts."""
    normalized = validate_turn_receipt(plan, receipt)
    if normalized["result_kind"] != "success":
        return None
    completed = normalized["completed_phases"]
    return PHASES[len(completed)] if len(completed) < len(PHASES) else None


def turn_committed(plan: Mapping[str, Any], receipt: Mapping[str, Any]) -> bool:
    """True only after successful writeback and verification of every phase."""
    normalized = validate_turn_receipt(plan, receipt)
    return (
        normalized["result_kind"] == "success"
        and normalized["completed_phases"] == list(PHASES)
        and normalized["state_written"]
        and normalized["verified"]
    )


def recovery_required(plan: Mapping[str, Any], receipt: Mapping[str, Any]) -> bool:
    """Identify the only valid partial-durable state: written but not verified."""
    normalized = validate_turn_receipt(plan, receipt)
    return normalized["state_written"] and not normalized["verified"]
