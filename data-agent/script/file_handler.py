from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = PROJECT_ROOT / "data"


def sanitize_query_for_filename(query: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9_-]+", "-", query.strip().lower()).strip("-")
    return normalized or "query"


def create_run_data_path(
    run_started_at: datetime,
    query: str,
    data_root: Optional[Path] = None,
) -> Path:
    root = data_root or DATA_ROOT
    run_folder = root / run_started_at.strftime("%Y-%m-%d_%H%M%S")
    run_folder.mkdir(parents=True, exist_ok=True)

    file_name = (
        f"{run_started_at.strftime('%Y-%m-%d-%H%M%S')}-"
        f"{sanitize_query_for_filename(query)}.json"
    )
    return run_folder / file_name


def write_run_json(output_path: Path, payload: Dict[str, Any]) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as output_file:
        json.dump(payload, output_file, ensure_ascii=False, indent=2)
    return output_path
