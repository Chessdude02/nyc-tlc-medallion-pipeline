"""One place that decides where every table and checkpoint lives."""

from __future__ import annotations

from dataclasses import dataclass

from src.common.config import Config


@dataclass(frozen=True)
class LakePaths:
    bronze: str
    silver: str
    gold: str
    checkpoints: str

    @classmethod
    def from_config(cls, cfg: Config) -> "LakePaths":
        root = cfg.lake_root.rstrip("/")
        return cls(
            bronze=f"{root}/bronze",
            silver=f"{root}/silver",
            gold=f"{root}/gold",
            checkpoints=f"{root}/checkpoints",
        )

    def table(self, layer: str, name: str) -> str:
        """Path of one Delta table, e.g. table('bronze', 'trips')."""
        base = getattr(self, layer)
        return f"{base}/{name}"

    def checkpoint(self, name: str) -> str:
        return f"{self.checkpoints}/{name}"
