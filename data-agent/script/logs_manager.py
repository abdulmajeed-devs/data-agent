from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOGS_ROOT = PROJECT_ROOT / "logs"
_REDACTED = "***REDACTED***"
SENSITIVE_KEYS = {
    "api_key",
    "x-rapidapi-key",
    "authorization",
    "token",
    "password",
    "secret",
}


@dataclass(frozen=True)
class RunLogger:
    file_path: Path


def create_run_logger(run_started_at: datetime, logs_root: Optional[Path] = None) -> RunLogger:
    root = logs_root or LOGS_ROOT
    root.mkdir(parents=True, exist_ok=True)
    log_file = root / f"log-{run_started_at.strftime('%Y-%m-%d-%H%M%S')}.txt"
    if not log_file.exists():
        log_file.write_text("", encoding="utf-8")
    return RunLogger(file_path=log_file)


def _sanitize_context(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned: Dict[str, Any] = {}
        for key, item in value.items():
            key_text = str(key)
            if key_text.lower() in SENSITIVE_KEYS:
                cleaned[key_text] = _REDACTED
            else:
                cleaned[key_text] = _sanitize_context(item)
        return cleaned

    if isinstance(value, list):
        return [_sanitize_context(item) for item in value]

    return value


def log_event(
    logger: RunLogger,
    level: str,
    message: str,
    context: Optional[Dict[str, Any]] = None,
) -> None:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] [{level.upper()}] {message}"

    if context:
        safe_context = _sanitize_context(context)
        context_text = json.dumps(safe_context, ensure_ascii=False, sort_keys=True)
        line = f"{line} | context={context_text}"

    with logger.file_path.open("a", encoding="utf-8") as log_file:
        log_file.write(line + "\n")
