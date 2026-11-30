"""Monthly replay: which month to land next and how to move it safely (Phase 5, D-41).

Pure Python. Serverless jobs may retry a failed task automatically, so every step is written to be
safe to run twice: the log row is written before the file moves, and a month that is not
`completed` is resumed instead of landing another one.
"""

from __future__ import annotations

import os
import shutil

LANDING, COMPLETED = "landing", "completed"


def plan_landing(replay_months: list[str], log: list[tuple[str, str]]) -> dict:
    """Decide the land step. `log` = [(month, status)].

    resume -> a month was started but not completed: continue it, land nothing new
    land   -> earliest month still in replay
    done   -> nothing left to replay
    """
    open_months = sorted(m for m, status in log if status != COMPLETED)
    if open_months:
        return {"action": "resume", "month": open_months[0]}
    if not replay_months:
        return {"action": "done", "month": None}
    return {"action": "land", "month": min(replay_months)}


def move_file(src: str, dst: str) -> str:
    """Move src -> dst so that a crash at any point can be repaired by calling again.

    Copies to dst first (via a temp name, then rename), checks the size, then deletes src.
    Returns what happened: moved | finished_partial | already_moved.
    """
    src_ok, dst_ok = os.path.exists(src), os.path.exists(dst)
    if dst_ok and not src_ok:
        return "already_moved"
    if dst_ok and src_ok:
        if os.path.getsize(src) != os.path.getsize(dst):
            raise RuntimeError(f"{dst} exists with a different size than {src}; not overwriting")
        os.remove(src)
        return "finished_partial"
    if not src_ok:
        raise FileNotFoundError(f"neither {src} nor {dst} exists")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".part"
    shutil.copyfile(src, tmp)
    if os.path.getsize(tmp) != os.path.getsize(src):
        os.remove(tmp)
        raise RuntimeError(f"copy of {src} is incomplete")
    os.replace(tmp, dst)
    os.remove(src)
    return "moved"
