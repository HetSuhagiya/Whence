# Recipe: Add a Chart Type

1. **Backend spec**: add the new chart type literal/enum to `ChartSpec` in `backend/app/compiler/spec.py` and `dashboards/models.py`.
2. **Compiler**: handle the new chart type in `backend/app/compiler/compiler.py` (keep SQL generation pure and validated).
3. **Frontend config & renderer**:
   - Add styling/dataset helpers in `frontend/src/components/dashboard/chartConfig.ts`.
   - Render the new chart type in `frontend/src/components/dashboard/ChartCard.tsx`.
4. **Tests**: add compiler snapshot/unit tests in `backend/tests/` and rendering tests in `frontend/src/tests/chart_styling.test.tsx`.
