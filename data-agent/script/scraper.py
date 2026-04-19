from __future__ import annotations

import argparse
import http.client
import json
from datetime import datetime
from typing import Any, Dict, List, Mapping, Optional
from urllib.parse import urlencode

try:
    from .api_config import build_query_params, get_request_headers, load_api_config
    from .file_filter import dedupe_records
    from .file_handler import create_run_data_path, write_run_json
    from .logs_manager import RunLogger, create_run_logger, log_event
except ImportError:
    # Allows running this file directly: python script/scraper.py
    from api_config import build_query_params, get_request_headers, load_api_config
    from file_filter import dedupe_records
    from file_handler import create_run_data_path, write_run_json
    from logs_manager import RunLogger, create_run_logger, log_event


CAPTURED_RECORD_KEYS = ("phone_number", "place_link", "website", "name")


def _project_record(record: Any) -> Dict[str, Any]:
    if isinstance(record, dict):
        return {key: record.get(key) for key in CAPTURED_RECORD_KEYS}
    return {key: None for key in CAPTURED_RECORD_KEYS}


def _project_records(records: List[Any]) -> List[Dict[str, Any]]:
    return [_project_record(record) for record in records]


def _fetch_api_payload(
    config: Mapping[str, Any],
    params: Mapping[str, Any],
    logger: RunLogger,
) -> Dict[str, Any]:
    host = str(config["host"])
    path = str(config["path"])
    request_path = f"{path}?{urlencode(params, doseq=True)}"
    headers = get_request_headers(str(config["api_key"]), host)

    log_event(
        logger,
        "INFO",
        "Sending API request",
        {
            "host": host,
            "path": path,
            "params": dict(params),
        },
    )

    connection = http.client.HTTPSConnection(host, timeout=int(config["timeout_seconds"]))
    status_code: Optional[int] = None
    reason = ""
    raw_text = ""

    try:
        connection.request("GET", request_path, headers=headers)
        response = connection.getresponse()
        status_code = response.status
        reason = response.reason or ""
        raw_text = response.read().decode("utf-8", errors="replace")
    finally:
        connection.close()

    if status_code is None:
        raise RuntimeError("Failed to receive a response from API.")

    log_event(
        logger,
        "INFO",
        "Received API response",
        {
            "status_code": status_code,
            "reason": reason,
        },
    )

    if status_code >= 400:
        body_snippet = raw_text[:500]
        raise RuntimeError(
            f"API request failed with status {status_code} {reason}. Body snippet: {body_snippet}"
        )

    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError("API response is not valid JSON.") from exc

    return {
        "payload": payload,
        "status_code": status_code,
        "reason": reason,
        "request_path": request_path,
    }


def run_scrape(
    query: Optional[str] = None,
    overrides: Optional[Mapping[str, Any]] = None,
) -> str:
    run_started_at = datetime.now()
    logger = create_run_logger(run_started_at)
    log_event(logger, "INFO", "Run started", {"run_started_at": run_started_at.isoformat()})

    try:
        config = load_api_config()

        merged_overrides: Dict[str, Any] = dict(overrides or {})
        if query is not None:
            merged_overrides["query"] = query

        params = build_query_params(merged_overrides)

        log_event(
            logger,
            "INFO",
            "Configuration loaded",
            {
                "host": config["host"],
                "path": config["path"],
                "timeout_seconds": config["timeout_seconds"],
                "params": params,
            },
        )

        api_result = _fetch_api_payload(config, params, logger)
        payload = api_result["payload"]

        api_status = payload.get("status")
        raw_records = payload.get("data")
        if not isinstance(raw_records, list):
            raise ValueError("API payload must contain a list in the 'data' field.")

        projected_records = _project_records(raw_records)

        log_event(
            logger,
            "INFO",
            "Parsed API payload",
            {
                "api_status": api_status,
                "raw_count": len(raw_records),
                "captured_fields": list(CAPTURED_RECORD_KEYS),
            },
        )

        dedupe_result = dedupe_records(projected_records)
        stats = dedupe_result["stats"]
        log_event(logger, "INFO", "Deduplication completed", stats)

        run_finished_at = datetime.now()
        output_payload: Dict[str, Any] = {
            "run_started_at": run_started_at.isoformat(),
            "run_finished_at": run_finished_at.isoformat(),
            "query": params.get("query"),
            "request_params": params,
            "api_status": api_status,
            "http_status": api_result["status_code"],
            "http_reason": api_result["reason"],
            "raw_count": stats["raw_count"],
            "deduped_count": stats["deduped_count"],
            "removed_count": stats["removed_count"],
            "dedupe_details": {
                "removed_by_website": stats["removed_by_website"],
                "removed_by_phone_number": stats["removed_by_phone_number"],
                "removed_by_fingerprint": stats["removed_by_fingerprint"],
            },
            "records": dedupe_result["records"],
        }

        output_path = create_run_data_path(run_started_at, str(params.get("query", "query")))
        write_run_json(output_path, output_payload)

        log_event(
            logger,
            "INFO",
            "Saved run output",
            {
                "output_path": str(output_path),
                "deduped_count": stats["deduped_count"],
            },
        )
        log_event(logger, "INFO", "Run completed successfully")
        return str(output_path)

    except Exception as exc:
        log_event(
            logger,
            "ERROR",
            "Run failed",
            {
                "error_type": type(exc).__name__,
                "error": str(exc),
            },
        )
        raise
    finally:
        log_event(logger, "INFO", "Run ended")


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the OpenClaw RapidAPI scraper.")
    parser.add_argument("--query", type=str, help="Search query value.")
    parser.add_argument("--limit", type=int, help="Maximum records to fetch (max 500).")
    parser.add_argument("--country", type=str, help="Country code, for example us.")
    parser.add_argument("--lang", type=str, help="Language code, for example en.")
    parser.add_argument("--lat", type=float, help="Latitude for the search point.")
    parser.add_argument("--lng", type=float, help="Longitude for the search point.")
    parser.add_argument("--offset", type=int, help="Pagination offset.")
    parser.add_argument("--zoom", type=int, help="Map zoom level.")
    return parser


def _args_to_overrides(args: argparse.Namespace) -> Dict[str, Any]:
    overrides: Dict[str, Any] = {}
    for key in ["query", "limit", "country", "lang", "lat", "lng", "offset", "zoom"]:
        value = getattr(args, key)
        if value is not None:
            overrides[key] = value
    return overrides


def main() -> None:
    parser = _build_arg_parser()
    args = parser.parse_args()

    overrides = _args_to_overrides(args)
    query = overrides.pop("query", None)

    output_path = run_scrape(query=query, overrides=overrides)
    print(f"Saved output to {output_path}")


if __name__ == "__main__":
    main()
