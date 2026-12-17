# Recipe: Add a Dashboard Planner Rule

1. **Add the rule** in `backend/app/dashboards/planner.py` as a pure function operating on `SemanticModel`, `Dimension`, and `Metric` definitions.
2. **No hardcoded dataset names**: rules must be domain-agnostic (verified by `test_planner_no_ecommerce_hardcoded_names`).
3. **Register**: invoke the rule in `DashboardPlanner.plan()`.
4. **Tests**: add a fixture test in `backend/tests/test_dashboards.py`.
