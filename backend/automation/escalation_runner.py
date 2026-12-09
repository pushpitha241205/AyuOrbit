"""Standalone escalation & reminder runner for cron / scheduled execution."""

from backend.database import SessionLocal
from backend.services.medication_service import evaluate_escalations


def run_once() -> dict:
    db = SessionLocal()
    try:
        return evaluate_escalations(db)
    finally:
        db.close()


if __name__ == "__main__":
    summary = run_once()
    print(f"Escalation run complete: {summary}")
