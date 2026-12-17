# AI usage note

**Tool:** Claude (Anthropic), using the Claude Code extension in VS Code.

**Prompt (summary):** "Build Question 2 – PlayArena Back-Office: an SQLite + standard-library Python console app with schema.sql, seed.sql, queries.sql, OOP models, a db layer, custom exceptions, a menu-driven main.py and the docs (normalisation, ER diagram, SQL command types)."

**What AI generated:** the first draft of the SQL files, the Python modules and the docs.

**What I checked and changed:**

| # | Check | Result / change |
|---|-------|-----------------|
| 1 | Ran every menu option, including bad input (see `docs/screenshots/`) | No crashes; every error shows a friendly message |
| 2 | Option 5 – enrollment + first payment in one transaction | A bad payment (amount 0, bad mode, over the fee) rolls back the enrollment too |
| 3 | Ran `queries.sql` and compared the results with the seed data | Changed Query 1 to exclude `Cancelled` enrollments |
| 4 | Constraint demo (`--constraint-demo`) | The insert fails with `CHECK constraint failed` |
| 5 | Security | Every query uses `?` placeholders; no string-built SQL |

All data is fictional (`@example.com`).
