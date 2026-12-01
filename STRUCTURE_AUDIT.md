# Whence Structure Audit (`STRUCTURE_AUDIT.md`)

> **Status**: Read-only audit (Step A). No code has been modified.
> **Ranked by Risk & Effort** for Step C refactoring.

---

## 1. High-Risk / High-Payoff Hot Spots

| Rank | File / Area | Findings | Risk | Effort |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `backend/app/dashboards/service.py` (764 lines) | `stream_explain` is **370 lines** (complexity 34), mixing SQL execution, window/baseline calculation, fallback synthetic deltas, and SSE orchestration. | High | Medium |
| 2 | `backend/app/semantic/service.py` (1,631 lines) | Largest backend file. `auto_suggest_for_table` is **491 lines**; 10 other functions >40 lines. Mixes CRUD, SQLite persistence, sampling, and heuristic inference. | High | High |
| 3 | `backend/app/adapters/base.py` (571 lines) | `[SECURITY]` SQL guard (`validate_sql`, `validate_metric_expression`, `validate_dimension_expression`) all exceed complexity 10 (15, 19, 15) and 40 lines (74, 85, 72). | High | Medium |
| 4 | `backend/app/compiler/compiler.py` (387 lines) | `compile()` is **299 lines** (complexity **52**). | High | Medium |
| 5 | `backend/app/connections/service.py` (905 lines) | `[SECURITY]` `test_connection` is **334 lines** (complexity 19); 4 other functions >40 lines. | High | Medium |
| 6 | `frontend/src/app/data/page.tsx` (1,640 lines) | Monolithic Next.js page with complexity **49**, inline fetching, state machines, and form logic. | Medium | High |
| 7 | `frontend/src/components/dashboard/ExplainDialog.tsx` (835 lines) | `ExplainDialog` has complexity **89**; `renderHighlightedText` (16), `startStream` (15). | Medium | Medium |
| 8 | `frontend/src/components/semantic/SemanticLayerManager.tsx` (1,151 lines) | Complexity **45**, mixes model/dimension/metric CRUD and UI state. | Medium | High |

---

## 2. Files Over 300 Lines

### Backend (`backend/app/`)
- `semantic/service.py` — 1,631 lines
- `connections/service.py` — 905 lines
- `dashboards/service.py` — 764 lines
- `explain/pipeline.py` — 573 lines
- `adapters/base.py` — 571 lines
- `explain/engine.py` — 473 lines
- `compiler/compiler.py` — 387 lines
- `adapters/bigquery_adapter.py` — 332 lines
- `narrative/client.py` — 312 lines

### Frontend (`frontend/src/`)
- `app/data/page.tsx` — 1,640 lines (1,506 non-blank/comment)
- `components/semantic/SemanticLayerManager.tsx` — 1,151 lines
- `components/dashboard/ExplainDialog.tsx` — 835 lines
- `lib/api.ts` — 801 lines
- `components/dashboard/ChartCard.tsx` — 766 lines
- `components/semantic/GuidedMetricBuilder.tsx` — 762 lines
- `app/dev/style/StyleGuideClient.tsx` — 752 lines
- `app/dashboards/[id]/page.tsx` — 493 lines
- `components/semantic/DimensionBuilderModal.tsx` — 419 lines

---

## 3. Functions Over 40 Lines or Over Complexity Limit

- **Backend (`C901 > 10` / `> 40` lines)**:
  - `compiler/compiler.py`: `compile` (299 lines, complexity 52)
  - `dashboards/service.py`: `stream_explain` (370 lines, complexity 34), plus `create_dashboard`, `list_dashboards`, `get_dashboard`, `add_chart`, `run_chart` (53–74 lines)
  - `semantic/service.py`: `auto_suggest_for_table` (491 lines), plus 10 CRUD/preview functions (43–98 lines)
  - `connections/service.py`: `test_connection` (334 lines, complexity 19), plus 4 functions (55–91 lines)
  - `explain/engine.py`: `run_from_data` (437 lines)
  - `explain/pipeline.py`: all 6 step functions (62–88 lines)
  - `explain/contribution.py`: `compute_additive_contributions` (93 lines), `compute_ratio_rate_mix_split` (102 lines)
  - `adapters/base.py`: `validate_sql` (74 lines, C901=15), `validate_metric_expression` (85 lines, C901=19), `validate_dimension_expression` (72 lines, C901=15), `run` (47 lines)
  - `dashboards/planner.py`: `plan` (198 lines, C901=13)
  - `narrative/`: `checker.py` (`collect_evidence_numbers` 126, `check` 86), `fallback.py` (`generate` 139), `client.py` (`generate_structured` 56, 100), `service.py` (`_build_user_prompt` 69, `generate_narrative` 72)
  - `demo_dataset.py`: `ensure_demo_ecommerce_dataset` (230 lines)

- **Frontend (`complexity > 12`)**:
  - `ExplainDialog.tsx`: `ExplainDialog` (89), `renderHighlightedText` (16), `startStream` (15)
  - `app/data/page.tsx`: `DataConnectionsPage` (49), plus 3 inline callbacks (22, 15, 15)
  - `app/dashboards/[id]/page.tsx`: `DashboardDetailPage` (46)
  - `SemanticLayerManager.tsx`: `SemanticLayerManager` (45)
  - `ChartCard.tsx`: `ChartCard` (41), `mapChartError` (15), `external` (13)
  - `GuidedMetricBuilder.tsx`: `GuidedMetricBuilder` (23), plus 2 callbacks (19, 19)
  - `TimingDistributionStrip.tsx`: `TimingDistributionStrip` (17)
  - `StepIndicator.tsx`: arrow callback (15)

---

## 4. Other Audit Categories

- **Circular imports**: None detected by ESLint `import/no-cycle` on frontend; none reported by Python runtime.
- **Untyped values crossing module boundaries**:
  - Backend: `dict[str, Any]` / raw row dicts in `dashboards/service.py` (`stream_explain`), `explain/engine.py`, and `narrative/fallback.py` (`ratio_decomposition: dict`).
  - Frontend: `lib/api.ts` types are hand-maintained rather than generated from FastAPI OpenAPI schema.
- **Magic numbers & thresholds**:
  - Scattered across `explain/engine.py` (`0.15`, `0.70`, `1.30`, `3`, `5`), `dashboards/service.py` (`0.04`, `10.0`, `0.6`, `12`, `0.15`), and `semantic/service.py` (`auto_suggest_for_table` cardinality/sample thresholds). Should be centralised in `config.py` / a documented `thresholds.py` with rationale.
- **Business logic in routers or React pages**:
  - `compiler/router.py`: `get_demo_chart_specs` (50 lines) builds specs directly in the router.
  - `frontend/src/app/data/page.tsx` and `frontend/src/app/dashboards/[id]/page.tsx`: contain data fetching, error mapping, and multi-step state logic that should move to feature hooks/components.
- **Leftover demo / dead code**:
  - `backend/app/demo_dataset.py` (230 lines) and `frontend/src/app/dev/style/StyleGuideClient.tsx` (752 lines) are dev/demo utilities; keep isolated from production paths.
