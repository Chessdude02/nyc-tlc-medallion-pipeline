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


PROMOTE, KEEP, BASELINE = "promote_challenger", "keep_deployed", "refreshed_historical_mean"


def champion_decision(
    challenger: dict[str, float],
    refreshed_mean: dict[str, float],
    deployed: dict[str, float],
    min_gain: float,
    max_busy_regression: float,
) -> dict:
    """Which model is champion after this month (D-46). All inputs: WAPE by bucket on the new month.

    1. promote the challenger if it passes D-43 against the refreshed historical mean AND is at
       least as good as the deployed champion overall and in the busy bucket (same history, D-42);
    2. else keep the deployed champion if it is at least as good as the refreshed mean overall;
    3. else the refreshed historical mean becomes champion.
    """
    checks = promotion_decision(challenger, refreshed_mean, min_gain, max_busy_regression)
    checks["vs_mean_ok"] = checks.pop("promote")
    checks["vs_deployed_all"] = round((deployed["all"] - challenger["all"]) / deployed["all"], 4)
    checks["vs_deployed_busy"] = round((deployed["busy"] - challenger["busy"]) / deployed["busy"], 4)
    checks["vs_deployed_ok"] = challenger["all"] <= deployed["all"] and challenger["busy"] <= deployed["busy"]
    if checks["vs_mean_ok"] and checks["vs_deployed_ok"]:
        checks["action"] = PROMOTE
    elif deployed["all"] <= refreshed_mean["all"]:
        checks["action"] = KEEP
    else:
        checks["action"] = BASELINE
    checks["promote"] = checks["action"] == PROMOTE
    return checks
