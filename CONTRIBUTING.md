# Contributing

Local repository. GitHub create and visibility changes are a separate governance vote.

1. This library validates in-memory dicts. Do not add network calls or file writes in the core module.
2. Fail closed on extra fields, skipped phases, and non-success durable claims.
3. Add a test for every new builder path or CLI command.
4. Install from this git source. There is no PyPI release.

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest tests/ -q
```
