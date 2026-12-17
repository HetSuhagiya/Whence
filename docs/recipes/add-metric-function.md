# Recipe: Add an Allowed Metric Function

1. **SQL Guard**: add the function name to the allowlist in `validate_metric_expression()` in `backend/app/adapters/base.py` (security-sensitive: requires security review).
2. **Compiler**: if the function requires special SQL dialect handling, update `backend/app/compiler/compiler.py`.
3. **Frontend builder**: expose the function in `frontend/src/components/semantic/GuidedMetricBuilder.tsx` if user-selectable.
4. **Tests**: add AST validation tests in `backend/tests/test_custom_definitions.py` and `test_semantic.py`.
