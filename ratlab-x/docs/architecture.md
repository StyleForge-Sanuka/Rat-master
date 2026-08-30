# Architecture

```text
Android Lab Client <-> Authenticated Flask API <-> SQLite
                                      |
                                      +-> Web Dashboard
```

The dashboard and API are designed for local laboratory use. Pairing and command endpoints require `X-Lab-Token` and commands are constrained to a hard-coded allowlist.
