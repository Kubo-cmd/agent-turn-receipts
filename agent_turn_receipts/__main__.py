"""CLI: build a plan or validate a plan/receipt pair. Adapter only."""
from __future__ import annotations

import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path

from agent_turn_receipts import (
    TurnReceiptError,
    __version__,
    build_turn_plan,
    objective_digest,
    recovery_required,
    turn_committed,
    validate_turn_plan,
    validate_turn_receipt,
)

USAGE = """agent-turn-receipts {version}

python3 -m agent_turn_receipts plan --run-id ID --workflow NAME --objective TEXT --authority HEX
python3 -m agent_turn_receipts validate PLAN.json RECEIPT.json
python3 -m agent_turn_receipts --help
""".format(version=__version__)


def _load_json(path: str) -> object:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help", "help"):
        print(USAGE)
        return 0
    if args[0] in ("-V", "--version"):
        print(__version__)
        return 0
    command = args[0]
    rest = args[1:]
    try:
        if command == "plan":
            parser = argparse.ArgumentParser(prog="agent-turn-receipts plan", add_help=True)
            parser.add_argument("--run-id", required=True)
            parser.add_argument("--workflow", required=True)
            parser.add_argument("--objective", required=True)
            parser.add_argument("--authority", required=True, help="64-char hex or raw token hashed")
            parsed = parser.parse_args(rest)
            authority = parsed.authority.strip().lower()
            if len(authority) != 64 or any(ch not in "0123456789abcdef" for ch in authority):
                authority = sha256(parsed.authority.encode("utf-8")).hexdigest()
            plan = build_turn_plan(
                run_id=parsed.run_id,
                workflow=parsed.workflow,
                objective_sha256=objective_digest(parsed.objective),
                authority_sha256=authority,
            )
            print(json.dumps(plan, indent=2, sort_keys=True))
            return 0
        if command == "validate":
            if len(rest) != 2:
                print("usage: python3 -m agent_turn_receipts validate PLAN.json RECEIPT.json", file=sys.stderr)
                return 2
            plan = validate_turn_plan(_load_json(rest[0]))
            receipt = validate_turn_receipt(plan, _load_json(rest[1]))
            print(json.dumps({
                "receipt": receipt,
                "committed": turn_committed(plan, receipt),
                "recovery_required": recovery_required(plan, receipt),
            }, indent=2, sort_keys=True))
            return 0
    except (TurnReceiptError, OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print("unknown command", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
