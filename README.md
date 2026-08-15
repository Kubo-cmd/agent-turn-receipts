# agent-turn-receipts

Fail-closed plan and receipt contracts for one agent turn.

An adapter, never an authority. Validates ordered progress. Binds a receipt to an existing run, objective digest, and authority digest. Does not dispatch work, write state, spend quota, update schedules, or acquire leases.

Local library. Not a fork. Not on PyPI. No GitHub remote this extract.

## Why this exists

Most agent logs are prose. This is an exact schema:

- plan fields are closed. Extra keys fail.
- phases must be an ordered prefix of `execute → result → validate → writeback → verify`
- `state_written` and `verified` must match completed phases
- non-success cannot claim durable completion
- objective text is hashed, never stored
- committed means every phase succeeded and was verified
- recovery means written but not verified — the only legal partial-durable state

`gh search repos "turn receipt agent"` returned no prior public name collision at extract time. That is not a uniqueness proof of the idea, only of the slug.

## Install

```bash
cd agent-turn-receipts
python3 -m pip install -e ".[dev]"
```

## API

```python
from hashlib import sha256
from agent_turn_receipts import (
    PHASES,
    build_turn_plan,
    objective_digest,
    next_phase,
    turn_committed,
    recovery_required,
)

plan = build_turn_plan(
    run_id="run-37",
    workflow="langgraph-kanban",
    objective_sha256=objective_digest("bounded local adaptation"),
    authority_sha256=sha256(b"existing-authority").hexdigest(),
)
receipt = {
    "schema_version": "lyta_turn_receipt_v1",
    "plan_sha256": plan["plan_sha256"],
    "run_id": plan["run_id"],
    "result_kind": "success",
    "completed_phases": ["execute", "result", "validate"],
    "state_written": False,
    "verified": False,
}
assert next_phase(plan, receipt) == "writeback"
assert turn_committed(plan, receipt) is False
assert recovery_required(plan, receipt) is False
assert PHASES[-1] == "verify"
```

## Tests

```bash
python3 -m pytest tests/ -q
```

## Related

- Portable governance extract: https://github.com/Kubo-cmd/agent-council
- Portable graph extract: https://github.com/Kubo-cmd/agent-touchpoint-graph
- Source module that stays untouched: local `lyta_turn_receipts.py` under the Hermes lyta_core tree

## License

MIT
