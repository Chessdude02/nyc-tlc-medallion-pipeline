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
