import os

import pytest

from nyc_taxi.replay import COMPLETED, LANDING, move_file, plan_landing
from nyc_taxi.training.gate import promotion_decision


def test_plan_lands_earliest_replay_month():
    assert plan_landing(["2026-05", "2026-04", "2026-06"], []) == {"action": "land", "month": "2026-04"}


def test_plan_resumes_unfinished_month_instead_of_landing_another():
    log = [("2026-04", COMPLETED), ("2026-05", LANDING)]
    assert plan_landing(["2026-06"], log) == {"action": "resume", "month": "2026-05"}


def test_plan_done_when_nothing_left():
    assert plan_landing([], [("2026-04", COMPLETED)]) == {"action": "done", "month": None}


def test_move_file_is_repeatable(tmp_path):
    src, dst = tmp_path / "replay" / "a.parquet", tmp_path / "landing" / "a.parquet"
    src.parent.mkdir()
    src.write_bytes(b"x" * 100)
    assert move_file(str(src), str(dst)) == "moved"
    assert dst.read_bytes() == b"x" * 100 and not src.exists()
    assert move_file(str(src), str(dst)) == "already_moved"  # retry after success


def test_move_file_finishes_a_crashed_move(tmp_path):
    src, dst = tmp_path / "replay" / "a.parquet", tmp_path / "landing" / "a.parquet"
    src.parent.mkdir()
    dst.parent.mkdir()
    src.write_bytes(b"y" * 10)
    dst.write_bytes(b"y" * 10)  # crashed after copy, before delete
    assert move_file(str(src), str(dst)) == "finished_partial"
    assert not src.exists() and dst.exists()


def test_move_file_refuses_conflicting_copy(tmp_path):
    src, dst = tmp_path / "a", tmp_path / "b"
    src.write_bytes(b"1")
    dst.write_bytes(b"22")
    with pytest.raises(RuntimeError):
        move_file(str(src), str(dst))
    assert os.path.exists(src)


def test_gate_promotes_only_clear_wins():
    ref = {"all": 0.200, "busy": 0.160}
    assert promotion_decision({"all": 0.190, "busy": 0.158}, ref, 0.02, 0.01)["promote"]  # 5% better
    small = promotion_decision({"all": 0.198, "busy": 0.150}, ref, 0.02, 0.01)  # only 1% better
    assert not small["promote"] and not small["overall_ok"]
    busy_worse = promotion_decision({"all": 0.180, "busy": 0.165}, ref, 0.02, 0.01)  # busy 3% worse
    assert not busy_worse["promote"] and busy_worse["overall_ok"] and not busy_worse["busy_ok"]


def test_champion_decision_on_the_real_replay_months():
    """Databricks results of replay runs 1-3 (4-dp WAPE). D-46 changes only June."""
    from nyc_taxi.training.gate import BASELINE, KEEP, PROMOTE, champion_decision

    def d(ch, hm, dep):
        return champion_decision(ch, hm, dep, 0.02, 0.01)["action"]

    def b(all_, busy):
        return {"all": all_, "busy": busy}

    april = d(b(0.1850, 0.1557), b(0.1929, 0.1614), b(0.1988, 0.1667))
    may = d(b(0.1950, 0.1681), b(0.2075, 0.1779), b(0.2011, 0.1729))
    june = d(b(0.2117, 0.1727), b(0.2181, 0.1762), b(0.2028, 0.1683))
    assert (april, may, june) == (PROMOTE, PROMOTE, KEEP)
    # deployed worse than the refreshed mean and challenger not good enough -> refreshed mean
    assert d(b(0.30, 0.20), b(0.20, 0.15), b(0.25, 0.18)) == BASELINE
