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

## 4. Golden set (your expectations)

Cases live in `eval/golden/*.yaml`. The three Olist cases (Black Friday 2017, March 2017 week, May 2017 week) are
`status: unlabelled`. For each, look at the data, then set:

```yaml
expected: none            # an analyst would expect nothing unusual / no single cause
# or
expected:
  top_drivers: [SP, health_beauty]   # segments expected among the engine's top 3
status: labelled
```

Run the report (recorded Olist artifact by default, live with a connection):

```bash
PYTHONPATH=backend .venv/bin/python3 -m eval.golden_runner
PYTHONPATH=backend .venv/bin/python3 -m eval.golden_runner --connection-id <id>
```

Each case prints expected, the engine's Evidence summary and MATCH, MISMATCH or UNLABELLED. Exit code 1 on any MISMATCH.
Export Right/Wrong verdicts from the Explain dialog to the same format with
`PYTHONPATH=backend .venv/bin/python3 -m app.feedback.export`.
