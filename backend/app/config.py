from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

import os
import yaml


@dataclass(frozen=True)
class AppConfig:
    feed_url: str
    refresh_hours: int
    min_fulltext_chars: int
    min_abstract_chars: int
    realtime: Dict[str, Any]
    summary: Dict[str, Any]
    storage_root_dir: str


def load_config() -> AppConfig:
    cfg_path = Path("/config/app_config.yaml")
    data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))

    return AppConfig(
        feed_url=data["feed_url"],
        refresh_hours=int(data["refresh_hours"]),
        min_fulltext_chars=int(data["min_fulltext_chars"]),
        min_abstract_chars=int(data["min_abstract_chars"]),
        realtime=data["realtime"],
        summary=data["summary"],
        storage_root_dir=data["storage"]["root_dir"],
    )


def get_env(name: str, default: str | None = None) -> str:
    val = os.getenv(name, default)
    if val is None or val.strip() == "":
        raise RuntimeError(f"Missing required env var: {name}")
    return val

