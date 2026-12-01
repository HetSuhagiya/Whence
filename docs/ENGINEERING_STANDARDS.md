# Whence Engineering Standards

> **Goal**: Someone new to the codebase can read it, reuse parts of it, and correct it safely.
> **Guiding principle**: *Deep modules* — a lot of behaviour behind a small, well-typed interface.

---

## 1. Backend Architecture & Layers

Dependencies **point inward only**:

```
api/routers  ──▶  services  ──▶  domain (explain, compiler rules)
                     │
                     ▼
                  adapters (BigQuery, DuckDB, SQLite, LLM)
```

- **Routers (`*/router.py`)**: Thin HTTP/SSE adapters. Parse/validate request schemas, call a service method, return response schemas. **No business logic, no SQL, no direct DB queries.**
- **Services (`*/service.py`)**: Application use cases and orchestration. Coordinate domain logic and adapters.
- **Domain (`explain/`, `compiler/`)**: Pure business/analytical logic. **Zero framework imports** (no FastAPI, SQLAlchemy, HTTP clients, or LLM SDKs). Tested in isolation with deterministic inputs.
- **Adapters (`adapters/`, `narrative/client.py`, `db.py`)**: Wrap the outside world (BigQuery, DuckDB, SQLite, LLM providers). Implement a narrow interface/protocol.

---

## 2. Frontend Architecture

- **Feature-first organisation** (target layout):
  - `features/data/` — connections, sources, tables, introspection
  - `features/semantic/` — models, dimensions, metrics, auto-suggest
  - `features/dashboard/` — dashboards, charts, explain dialog, evidence panels
- **Thin pages (`app/**/page.tsx`)**: Route entry points that compose feature components and hooks; no complex state machines or data-fetching logic inline.
- **Shared primitives (`components/ui/`)**: Reusable, accessible UI building blocks (Radix + Tailwind).
- **Hooks**: Encapsulate data fetching, polling/SSE, and feature state.
- **One typed API client (`lib/api.ts`)**: Single place for HTTP/SSE calls, error normalisation, and request/response types.
- **Size guidelines** (split by responsibility, not mechanically by line count):
  - Components: **~200 lines** max
  - Files: **~300 lines** max
  - Functions: **~40 lines** max

---

## 3. One Place Per Rule

Never duplicate domain rules or magic numbers across files:

- **SQL guard**: `backend/app/adapters/base.py` (`validate_sql`, `validate_metric_expression`, `validate_dimension_expression`).
- **Date window computation**: One shared helper for current/baseline window calculation.
- **Error-to-message mapping**: One place per layer (e.g. `connections/models.py` for BigQuery/warehouse errors, `lib/api.ts` on frontend).
- **Number & currency formatting**: One shared formatter module on frontend.
- **Colour tokens**: Defined once in CSS/Tailwind theme and `chartConfig.ts`.
- **Thresholds & constants**: Every analytical/operational threshold (confidence cutoffs, minimum support, z-critical value, cardinality limits, sample sizes) lives in **one documented settings module** with its rationale. **No magic numbers.**

---

## 4. Types at Every Boundary

- **Backend**: Pydantic models between modules/layers. **No untyped `dict`s** crossing layer boundaries. `mypy --strict` must pass.
- **Frontend**: **No `any`**. Generate TypeScript API types from the backend OpenAPI schema so frontend and backend contracts cannot drift.

---

## 5. Error Handling

- Raise **typed domain errors** in domain and service layers.
- Map domain errors to **plain, actionable user messages** in one place.
- Keep technical details (stack traces, raw SQL, provider codes) behind **"Show technical details"** in the UI.

---

## 6. Configuration

- **One typed settings module** (`backend/app/config.py`).
- Nothing outside `config.py` reads `os.environ` or `os.getenv` directly.

---

## 7. Extension Seams

Adding a new:
- warehouse adapter
- chart type
- explain pipeline step
- allowed metric function
- LLM provider
- dashboard planner rule

should mean **adding one file and registering it**, not editing five unrelated files. See [docs/recipes/](recipes/) for step-by-step guides.

---

## 8. Testing

- **Mirror the source tree** in `backend/tests/` and `frontend/src/tests/`.
- **Describe behaviour in the test name** (e.g. `test_rate_mix_split_hand_calculated_exact_decomposition`).
- **Share fixtures** in `conftest.py` / `tests/setup.ts`.
- **No network in unit tests**; use fakes/mocks for external warehouses and LLMs.
- **Fixed seeds** for any randomised or synthetic data generation.

---

## 9. Comments, Docstrings & Hygiene

- Comments explain **WHY**, not *what*. Include a reference/formula for non-obvious maths (rate & mix decomposition, MAD noise, Bonferroni correction).
- Public functions and classes have a **short docstring**.
- **No commented-out code**, **no dead flags**, **no `TODO` without a ticket number** (e.g. `TODO(WH-123): ...`).

---

## 10. Security-Sensitive Modules

Modules marked `[SECURITY]` in [ARCHITECTURE.md](../ARCHITECTURE.md) — including the SQL guard, credential encryption (`crypto.py`), and connection management — require a **security review** on any change.
