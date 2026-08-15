# Changelog

## 0.1.1

- `build_turn_receipt` binds markers to completed phases.
- CLI: `plan` and `validate`. Unknown command exits 2.
- Fail-closed tests for tokens, digests, schema, run mismatch, result kinds.
- CI on Python 3.10 and 3.12. CONTRIBUTING.md. `py.typed`.

## 0.1.0

- Portable extract of the fail-closed turn plan/receipt contract.
- Exact field sets, ordered phases, writeback/verify markers.
- Native 11-test suite ported to pytest.
