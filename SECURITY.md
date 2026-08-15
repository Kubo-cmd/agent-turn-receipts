# Security

This library validates in-memory dicts. It does not open sockets, run shell, or write files.

- Treat plan and receipt fields as untrusted input.
- Objective text is hashed, never stored.
- Extra fields fail closed. Do not loosen the schema to carry secrets.
- Install from this local tree. There is no PyPI release.
