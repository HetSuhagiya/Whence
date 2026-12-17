# Recipe: Add a Warehouse Adapter

1. **Create the adapter** in `backend/app/adapters/<name>_adapter.py` implementing the `WarehouseAdapter` base interface in `backend/app/adapters/base.py` (`introspect`, `run`, `sample_rows`, etc.).
2. **Route all SQL through the guard**: ensure every query passes `validate_sql()` from `adapters/base.py` before execution.
3. **Map errors**: translate warehouse-specific exceptions into typed domain errors in one place (similar to `map_bigquery_error` in `connections/models.py`).
4. **Register the adapter**: add the new connection type to `connections/service.py` (or the adapter factory) and `connections/models.py`.
5. **Add unit tests** in `backend/tests/test_<name>_adapter.py` using fakes/in-memory fixtures (no live network calls).
