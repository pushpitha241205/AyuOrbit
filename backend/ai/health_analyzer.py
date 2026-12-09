from typing import Any, Optional

import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models.monitoring import HealthReading


DEFAULT_THRESHOLDS = {
    "hr_min": 50.0,
    "hr_max": 110.0,
    "spo2_min": 92.0,
    "temp_min": 35.5,
    "temp_max": 38.0,
}


def evaluate_rule_alerts(
    heart_rate: Optional[float],
    spo2: Optional[float],
    temp_c: Optional[float],
    thresholds: Optional[dict[str, float]] = None,
) -> list[str]:
    """Rule-based wellness threshold alerts (never clinical diagnoses)."""
    cfg = thresholds or DEFAULT_THRESHOLDS
    alerts: list[str] = []
    if heart_rate is not None:
        if heart_rate < cfg["hr_min"]:
            alerts.append(f"Low heart rate reading ({heart_rate} bpm < {cfg['hr_min']} bpm)")
        elif heart_rate > cfg["hr_max"]:
            alerts.append(f"Elevated heart rate reading ({heart_rate} bpm > {cfg['hr_max']} bpm)")
    if spo2 is not None and spo2 < cfg["spo2_min"]:
        alerts.append(f"Low estimated SpO2 reading ({spo2}% < {cfg['spo2_min']}%)")
    if temp_c is not None:
        if temp_c < cfg["temp_min"]:
            alerts.append(f"Low body temperature reading ({temp_c}°C < {cfg['temp_min']}°C)")
        elif temp_c > cfg["temp_max"]:
            alerts.append(f"Elevated temperature reading ({temp_c}°C > {cfg['temp_max']}°C)")
    return alerts


def analyze_health_trends(
    db: Session,
    elderly_id: int,
    thresholds: Optional[dict[str, float]] = None,
) -> dict[str, Any]:
    """Run rule-based summary + Scikit-learn IsolationForest anomaly detection on recent readings."""
    readings = list(
        db.scalars(
            select(HealthReading)
            .where(HealthReading.elderly_id == elderly_id)
            .order_by(HealthReading.recorded_at_utc.asc())
            .limit(100)
        ).all()
    )
    if not readings:
        return {
            "elderly_id": elderly_id,
            "reading_count": 0,
            "rule_alerts": [],
            "ml_anomaly_detected": False,
            "ml_model": "IsolationForest (insufficient data)",
            "summary": "No health readings recorded yet.",
            "disclaimer": "AyuOrbit health analytics provide informational wellness trends only and are not medical diagnoses.",
        }

    latest = readings[-1]
    latest_hr = float(latest.heart_rate_bpm) if latest.heart_rate_bpm is not None else None
    latest_spo2 = float(latest.estimated_spo2_pct) if latest.estimated_spo2_pct is not None else None
    latest_temp = float(latest.temperature_c) if latest.temperature_c is not None else None

    rule_alerts = evaluate_rule_alerts(latest_hr, latest_spo2, latest_temp, thresholds)

    hr_vals = [float(r.heart_rate_bpm) for r in readings if r.heart_rate_bpm is not None]
    spo2_vals = [float(r.estimated_spo2_pct) for r in readings if r.estimated_spo2_pct is not None]
    temp_vals = [float(r.temperature_c) for r in readings if r.temperature_c is not None]

    # Build multivariate feature matrix for IsolationForest when >= 5 complete-enough points exist
    feature_rows = []
    for r in readings:
        hr = float(r.heart_rate_bpm) if r.heart_rate_bpm is not None else (np.mean(hr_vals) if hr_vals else 72.0)
        sp = float(r.estimated_spo2_pct) if r.estimated_spo2_pct is not None else (np.mean(spo2_vals) if spo2_vals else 97.0)
        tp = float(r.temperature_c) if r.temperature_c is not None else (np.mean(temp_vals) if temp_vals else 36.7)
        feature_rows.append([hr, sp, tp])

    ml_anomaly = False
    anomaly_score = 0.0
    model_status = "IsolationForest (needs >= 5 readings)"

    if len(feature_rows) >= 5:
        X = np.array(feature_rows, dtype=float)
        clf = IsolationForest(contamination=0.15, random_state=42)
        preds = clf.fit_predict(X)
        scores = clf.decision_function(X)
        ml_anomaly = bool(preds[-1] == -1)
        anomaly_score = round(float(scores[-1]), 4)
        model_status = "IsolationForest (active)"

    return {
        "elderly_id": elderly_id,
        "reading_count": len(readings),
        "latest_reading": {
            "heart_rate_bpm": latest_hr,
            "estimated_spo2_pct": latest_spo2,
            "temperature_c": latest_temp,
            "is_estimated": latest.is_estimated,
            "recorded_at_utc": latest.recorded_at_utc.isoformat(),
        },
        "averages": {
            "avg_heart_rate_bpm": round(float(np.mean(hr_vals)), 1) if hr_vals else None,
            "avg_estimated_spo2_pct": round(float(np.mean(spo2_vals)), 1) if spo2_vals else None,
            "avg_temperature_c": round(float(np.mean(temp_vals)), 2) if temp_vals else None,
        },
        "rule_alerts": rule_alerts,
        "ml_anomaly_detected": ml_anomaly,
        "ml_anomaly_score": anomaly_score,
        "ml_model": model_status,
        "disclaimer": "Estimated readings and AI trend alerts are wellness indicators only and are not a medical diagnosis.",
    }
