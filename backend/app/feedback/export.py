"""Export stored Explain verdicts to the golden-set YAML format.

    PYTHONPATH=backend .venv/bin/python3 -m app.feedback.export [--out eval/golden]

Each verdict becomes one eval/golden/feedback_<id>.yaml with source "feedback:<id>".
Thumbs up: the engine's own top drivers (or "none" when it said Low with no cause) become
the expected answer, status "labelled". Thumbs down: status "unlabelled" with the engine's
answer and the note recorded, awaiting the correct answer from the analyst.
The full Evidence snapshot is written next to it as feedback_<id>.evidence.json.
"""

import argparse
import json
from pathlib import Path
from typing import Any

import yaml

from app.feedback.service import feedback_service


def row_to_case(row: dict[str, Any]) -> dict[str, Any]:
    ev = row["evidence"]
    drivers = ev.get("drivers") or []
    top = [d.get("segment_value") for d in drivers[:3] if d.get("segment_value")]
    up = row["verdict"] == "up"
    if up:
        expected: Any = "none" if ev.get("confidence") == "Low" else {"top_drivers": top[:1]}
    else:
        expected = None
    bw = ev.get("baseline_window") or {}
    cw = ev.get("current_window") or {}
    note = (row.get("note") or "").strip()
    return {
        "id": f"feedback_{row['id'][:8]}",
        "source": f"feedback:{row['id']}",
        "metric": ev.get("metric_name", ""),
        "window": {
            "grain": ev.get("time_grain", ""),
            "start": cw.get("start", ""),
            "end": cw.get("end", ""),
        },
        "baseline": {"start": bw.get("start", ""), "end": bw.get("end", "")},
        "expected": expected,
        "status": "labelled" if up else "unlabelled",
        "verdict": row["verdict"],
        "engine_version": row.get("engine_version"),
        "engine_said": {"confidence": ev.get("confidence"), "top_drivers": top},
        "notes": (
            f"From user feedback ({'thumbs up' if up else 'thumbs down, awaiting correct answer'}). "
            + (f"Note: {note}" if note else "No note.")
        ),
    }


def export_all(out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for row in feedback_service.list_rows():
        case = row_to_case(row)
        path = out_dir / f"{case['id']}.yaml"
        path.write_text(yaml.safe_dump(case, sort_keys=False), encoding="utf-8")
        (out_dir / f"{case['id']}.evidence.json").write_text(
            json.dumps(row["evidence"], indent=2), encoding="utf-8"
        )
        written.append(path)
    return written


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("eval/golden"))
    args = ap.parse_args()
    paths = export_all(args.out)
    print(f"Exported {len(paths)} verdict(s) to {args.out}")


if __name__ == "__main__":
    main()
