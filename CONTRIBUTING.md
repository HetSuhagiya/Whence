# Contributing to Whence

## Setup

1. **Backend**:
   ```bash
   python3.12 -m venv .venv
   .venv/bin/pip install -r backend/requirements.txt
   ```
2. **Frontend**:
   ```bash
   npm install
   cd frontend && npm install
   ```
3. **Environment**:
   Copy `.env.example` to `.env` and set `WHENCE_ENCRYPTION_KEY` (and optional LLM/BigQuery keys).

## Running Checks

Run the full verification suite before pushing:

```bash
make check
```

Individual checks:
- `make lint` — ESLint (frontend) + Ruff (backend)
- `make format-check` — Ruff formatting check
- `make typecheck` — `tsc --noEmit` (frontend) + `mypy` (backend)
- `make test` — Vitest (frontend) + Pytest (backend)
- `make build` — Next.js production build
- `npm run eval` — Statistical & narrative evaluation suite

## Branch & Commit Conventions

- **Branches**: `feat/<ticket>-short-desc`, `fix/<ticket>-short-desc`, `refactor/<ticket>-short-desc`
- **Commits**: Conventional commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`).
  - Keep structural moves/renames in separate commits from logic changes.

## Definition of Done

- [ ] `make check` passes with zero errors.
- [ ] New/changed behaviour has unit tests mirroring the source tree.
- [ ] Follows [docs/ENGINEERING_STANDARDS.md](docs/ENGINEERING_STANDARDS.md) layer boundaries and size limits.
- [ ] No new magic numbers, untyped dicts across boundaries, or `any` types.
- [ ] Docs (`ARCHITECTURE.md`, `PROJECT_STRUCTURE.md`, `CONTEXT.md`) updated if structure or domain terms changed.

## Adding a Ticket

1. Create a ticket spec in `docs/tickets/` following existing ticket format.
2. Implement in small, reviewable commits on a feature branch.
3. Verify with `make check` and update `PROGRESS.md` / `CHANGELOG.md` as appropriate.

## Engine Change Policy

Changes to `backend/app/explain/` that alter behaviour (maths, thresholds, confidence rules, detectors)
require, in the same PR:

1. A failing case added first: a benchmark scenario (`eval/scenarios/`) or a golden case (`eval/golden/`).
2. `make engine-bench` output before and after.
3. An updated `docs/engine_baseline.json` (`PYTHONPATH=backend .venv/bin/python3 -m eval.bench --update-baseline`).
4. A `CHANGELOG.md` entry and an `ENGINE_VERSION` bump in `backend/app/explain/config.py`.
5. Test seeds are never used for tuning. Full policy: [docs/ENGINE_SPEC.md](docs/ENGINE_SPEC.md) section 10.

No threshold changes "because it feels better". `make check` fails if any benchmark metric gets worse than the baseline.
