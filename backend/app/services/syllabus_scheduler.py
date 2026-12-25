"""Persistent CBSE Class 12 syllabus monitoring scheduler (2025-26 & 2026-27).

Runs standalone outside FastAPI's request lifecycle so periodic checks persist
across backend restarts:
    python -m app.services.syllabus_scheduler --check-all
    python -m app.services.syllabus_scheduler --daemon --interval-hours 24
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from app.config import BASE_DIR
from app.database import SessionLocal
from app.services.version_service import check_official_cbse_syllabus

STATE_FILE = BASE_DIR / "data" / "syllabus_scheduler_state.json"

CBSE_ACADEMIC_SOURCES = [
    ("2025-26", "https://cbseacademic.nic.in/curriculum_2025.html"),
    ("2026-27", "https://cbseacademic.nic.in/curriculum_2026.html"),
]


def read_scheduler_status() -> dict:
    if not STATE_FILE.exists():
        return {
            "configured": True,
            "sessions_monitored": [s for s, _ in CBSE_ACADEMIC_SOURCES],
            "mode": "external_worker_or_cron",
            "last_run_at": None,
            "last_results": [],
            "command": "python -m app.services.syllabus_scheduler --check-all",
        }
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        data["configured"] = True
        data["command"] = "python -m app.services.syllabus_scheduler --check-all"
        return data
    except Exception:
        return {
            "configured": True,
            "sessions_monitored": [s for s, _ in CBSE_ACADEMIC_SOURCES],
            "last_run_at": None,
            "last_results": [],
            "error": "Could not read scheduler state file.",
        }


def run_all_checks(admin_id: int | None = None) -> dict:
    db = SessionLocal()
    results = []
    try:
        for session_label, url in CBSE_ACADEMIC_SOURCES:
            rec = check_official_cbse_syllabus(
                db,
                source_url=url,
                academic_session=session_label,
                admin_id=admin_id,
            )
            results.append(
                {
                    "academic_session": session_label,
                    "source_url": url,
                    "version_number": rec.version_number,
                    "update_status": rec.update_status,
                    "extraction_errors": rec.extraction_errors,
                    "checked_at": rec.last_checked_at.isoformat() if rec.last_checked_at else None,
                }
            )
    finally:
        db.close()

    state = {
        "sessions_monitored": [s for s, _ in CBSE_ACADEMIC_SOURCES],
        "mode": "external_worker_or_cron",
        "last_run_at": datetime.now(timezone.utc).isoformat(),
        "last_results": results,
    }
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return state


def main() -> None:
    parser = argparse.ArgumentParser(description="Persistent CBSE Class 12 syllabus monitor")
    parser.add_argument("--check-all", action="store_true", help="Run one check for 2025-26 & 2026-27")
    parser.add_argument("--daemon", action="store_true", help="Run continuously on interval")
    parser.add_argument("--interval-hours", type=float, default=24.0, help="Hours between daemon checks")
    args = parser.parse_args()

    if args.daemon:
        secs = max(60.0, args.interval_hours * 3600.0)
        while True:
            print(json.dumps(run_all_checks(), indent=2), flush=True)
            time.sleep(secs)
    else:
        print(json.dumps(run_all_checks(), indent=2))


if __name__ == "__main__":
    main()
