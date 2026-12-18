# Engineering contract
Work in 3-8-file checkpoints, run tests, update CHECKPOINT.md, stop at each checkpoint. All test data synthetic; never commit real data or secrets.
Two phases only: Phase 1 local single-user (SQLite, FastAPI, React/TS/Vite, Ollama last); Phase 2 public multi-tenant (PostgreSQL, RLS, MFA). See docs/adr/0016-two-phase-architecture.md.
Decimal only for money/tax. AI explains deterministic results, never computes them, never writes records.
Do not edit Alembic 0004/0005 or rewrite git history; SQLite uses a separate migration tree.
No public vault routes until the PG gate in docs/UNTESTED-REGISTER.md passes.
Report test status as PASSED/FAILED/SKIPPED/NOT EXECUTED/BLOCKED. Inventory: docs/COMPONENT-INVENTORY.md.
Untested code must be listed in docs/PENDING-TESTS.md with command and expected result; never claim it works until run.
Owner pre-handoff tasks: docs/OWNER-CHECKLIST.md. Start here when resuming: docs/HANDOFF.md and docs/NEXT-AGENT-PROMPT.md.
