# Recipe: Add an LLM Provider

1. **Implement the client** in `backend/app/narrative/client.py` following the `LLMClient` protocol (`generate_structured`).
2. **Config**: add any required API key/model settings to `backend/app/config.py` (never read `os.environ` elsewhere).
3. **Register**: wire the provider selection in `narrative/service.py` / `config.py`.
4. **Verify safety**: ensure `narrative/checker.py` still validates all numbers and `narrative/fallback.py` remains the zero-key fallback.
5. **Tests**: add unit tests in `backend/tests/test_narrative.py` with a fake client (no network).
