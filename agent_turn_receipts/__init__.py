"""agent-turn-receipts — fail-closed plan/receipt contracts for agent turns."""

from agent_turn_receipts.receipts import (
    PHASES,
    PLAN_SCHEMA,
    RECEIPT_SCHEMA,
    RESULT_KINDS,
    TurnReceiptError,
    build_turn_plan,
    build_turn_receipt,
    next_phase,
    objective_digest,
    recovery_required,
    turn_committed,
    validate_turn_plan,
    validate_turn_receipt,
)

__all__ = [
    "PHASES",
    "PLAN_SCHEMA",
    "RECEIPT_SCHEMA",
    "RESULT_KINDS",
    "TurnReceiptError",
    "build_turn_plan",
    "build_turn_receipt",
    "next_phase",
    "objective_digest",
    "recovery_required",
    "turn_committed",
    "validate_turn_plan",
    "validate_turn_receipt",
]
__version__ = "0.1.1"
