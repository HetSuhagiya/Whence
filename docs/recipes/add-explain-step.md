# Recipe: Add an Explain Pipeline Step

1. **Keep it pure**: `backend/app/explain/` must have **zero** web, DB, or LLM imports (enforced by `test_explain_imports.py`).
2. **Add the step function** in `backend/app/explain/pipeline.py` (or a dedicated module under `explain/`) taking typed `ExplainContext` / models from `explain/models.py`.
3. **Register the step** in `ExplainEngine.run_from_data()` in `backend/app/explain/engine.py` and emit its progress event.
4. **Add unit tests** in `backend/tests/test_explain.py` or `test_explain_v2.py` with deterministic, fixed-seed inputs.
