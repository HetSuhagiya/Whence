# Whence Architecture

## Module Map

```
whence/
├── backend/app/
│   ├── main.py                  # FastAPI app, router registration, lifespan
│   ├── config.py                # Typed settings (single source of env config)
│   ├── db.py                    # SQLite metadata engine & session management
│   ├── crypto.py       [SEC]    # Fernet credential encryption/decryption
│   ├── audit.py                 # Structured audit logging
│   ├── demo_dataset.py          # Local DuckDB demo dataset seeder
│   ├── adapters/       [SEC]    # Warehouse adapters + SQL guard (base, duckdb, bigquery)
│   ├── connections/    [SEC]    # Connection CRUD, testing, table introspection
│   ├── semantic/                # Semantic models, dimensions, metrics, auto-suggest
│   ├── compiler/                # ChartSpec -> validated SQL query compiler
│   ├── dashboards/              # Dashboard CRUD, planner, chart run, explain SSE
│   ├── explain/                 # Pure statistical explain engine (zero web/LLM imports)
│   └── narrative/               # LLM narrative generation + number checker + fallback
└── frontend/src/
    ├── app/                     # Next.js App Router pages (/, /data, /dashboards/[id])
    ├── components/
    │   ├── ui/                  # Shared Radix/Tailwind primitives
    │   ├── shell/               # AppShell layout & navigation
    │   ├── navigation/          # StepIndicator
    │   ├── semantic/            # SemanticLayerManager, builders
    │   └── dashboard/           # ChartCard, ExplainDialog, evidence panels
    └── lib/                     # Typed API client (api.ts) and utilities
```

> **`[SEC]` Security-Sensitive Modules**: `adapters/base.py` (SQL guard), `crypto.py` (credential encryption), `connections/` (warehouse credentials & execution). Any change to these modules requires a security review.

---

## Layer Diagram

```mermaid
flowchart TD
    UI["Frontend (Next.js / React)"] -->|"HTTP / SSE (api.ts)"| Routers["API Routers (*/router.py)"]
    Routers --> Services["Services (*/service.py)"]
    Services --> Domain["Pure Domain (explain/, compiler/)"]
    Services --> Adapters["Adapters (adapters/, narrative/client.py, db.py)"]
    Adapters --> Warehouses["External: DuckDB / BigQuery / SQLite / LLM"]
```

---

## Data Flow: "Click a Point, Get an Explanation"

1. **User clicks a data point** on a chart in `frontend/src/components/dashboard/ChartCard.tsx`.
2. `ChartCard` opens `frontend/src/components/dashboard/ExplainDialog.tsx` and calls `streamExplain()` in `frontend/src/lib/api.ts`.
3. `POST /api/dashboards/{id}/charts/{chart_id}/explain` is handled by `backend/app/dashboards/router.py`, which delegates to `stream_explain()` in `backend/app/dashboards/service.py`.
4. `dashboards/service.py` loads the chart's `ChartSpec`, semantic model, dimensions, and metrics from SQLite (`db.py`), and resolves the warehouse adapter (`adapters/duckdb_adapter.py` or `adapters/bigquery_adapter.py`).
5. `dashboards/service.py` invokes `backend/app/explain/engine.py` (`ExplainEngine`), which runs the pure statistical pipeline in `backend/app/explain/pipeline.py` and `backend/app/explain/contribution.py`:
   - `step_size_and_noise_check` (median/MAD baseline)
   - `step_driver_search` (single-dimension attribution + rate/mix split)
   - `step_two_way_drill` (top-driver 2-way interaction)
   - `step_data_quality_scan` (completeness & zero-drop checks)
   - `step_compute_confidence` (scorecard)
   - `step_assemble_evidence` (typed `ExplainEvidence` payload)
6. Each step emits an SSE progress event back through `dashboards/service.py` → `dashboards/router.py` → `ExplainDialog.tsx`.
7. Once `ExplainEvidence` is assembled, `dashboards/service.py` calls `backend/app/narrative/service.py`:
   - `narrative/client.py` calls the configured LLM provider (if key present), or `narrative/fallback.py` generates a deterministic summary.
   - `narrative/checker.py` verifies every number in the narrative against `ExplainEvidence` (no invented figures).
8. `ExplainDialog.tsx` renders the narrative, `ConfidenceScorecard`, `ExplainWaterfall`, `RatioDecompositionPanel`, `SegmentComparisonTable`, `TimingDistributionStrip`, and `NextInquiriesList`.
