# Olist Real-Data Verification (`docs/OLIST_CHECK.md`)

Run this locally on your machine (where BigQuery credentials and the saved connection are available):

## 1. Engine Path (Direct)
```bash
PYTHONPATH=backend .venv/bin/python3 eval/run_olist_real_data.py --connection-id <id>
```
The script reads the saved connection's encrypted credentials from SQLite (`whence_local.db`) using `WHENCE_ENCRYPTION_KEY` from `.env` via `app/crypto.py`.

## 2. Dashboard Path (`--via-dashboard`)
With the backend running on `http://127.0.0.1:8000`:
```bash
PYTHONPATH=backend .venv/bin/python3 eval/run_olist_real_data.py --connection-id <id> --via-dashboard
```

## 3. Expected Output Format
- Six Olist period Evidence summaries (including Black Friday 2017: `$175,819.69` to `$407,169.06`, `+131.6%`).
- Per-period `PASS` / `FAIL` parity status comparing the dashboard `stream_explain` Evidence against the direct `ExplainEngine` Evidence.
