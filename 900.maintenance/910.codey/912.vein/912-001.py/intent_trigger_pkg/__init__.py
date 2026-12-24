#!/usr/bin/env python3
"""Universal non-blocking 1-line auto-rule nudge & task-unit thread-split package."""
from __future__ import annotations

import os
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]


def resolve_folder_by_id(_fid: str, fallback: Path) -> Path:
    """Resolve folder path safely with dynamic fallback."""
    return Path(fallback)


from .one_line_nudges import (  # noqa: E402
    build_nudge_preinvocation_result,
    default_nudge_state_path,
    default_nudges_json_path,
    load_nudges_config,
    match_one_line_nudge,
)
from .thread_split_nudge import (  # noqa: E402
    append_thread_split_step,
    default_thread_split_state_path,
    evaluate_thread_split_nudge,
    normalize_topic_group,
)

__all__ = [
    "SCRIPTS_DIR",
    "append_thread_split_step",
    "build_nudge_preinvocation_result",
    "default_nudge_state_path",
    "default_nudges_json_path",
    "default_thread_split_state_path",
    "evaluate_thread_split_nudge",
    "load_nudges_config",
    "match_one_line_nudge",
    "normalize_topic_group",
    "resolve_folder_by_id",
]
