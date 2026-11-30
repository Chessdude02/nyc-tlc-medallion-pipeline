"""Promotion gate for the monthly retraining (Phase 5, D-43; refines D-09). Pure Python."""

from __future__ import annotations


def promotion_decision(
    challenger: dict[str, float],
    reference: dict[str, float],
    min_gain: float,
    max_busy_regression: float,
) -> dict:
    """Promote the challenger only if it is clearly better overall and not worse in busy zones.

    `challenger` / `reference`: WAPE by bucket, at least keys "all" and "busy".
    Gain and regression are relative to the reference (champion method refit on the same data).
    """
    gain = (reference["all"] - challenger["all"]) / reference["all"]
    busy_change = (challenger["busy"] - reference["busy"]) / reference["busy"]
    checks = {
        "overall_gain": round(gain, 4),
        "overall_gain_needed": min_gain,
        "busy_change": round(busy_change, 4),
        "busy_change_allowed": max_busy_regression,
        "overall_ok": gain >= min_gain,
        "busy_ok": busy_change <= max_busy_regression,
    }
    checks["promote"] = checks["overall_ok"] and checks["busy_ok"]
    return checks
