from __future__ import annotations

import os
from copy import deepcopy
from typing import Any, Dict, Mapping, Optional

RAPIDAPI_HOST = "maps-data.p.rapidapi.com"
RAPIDAPI_PATH = "/searchmaps.php"
DEFAULT_TIMEOUT_SECONDS = 30

# Users can edit these defaults directly.
DEFAULT_QUERY_PARAMS: Dict[str, Any] = {
    "query": "restaurant",
    "limit": 20,
    "country": "us",
    "lang": "en",
    "lat": 51.5072,
    "lng": 0.12,
    "offset": 0,
    "zoom": 13,
}


def _require_non_empty_string(value: Any, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be a string.")
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{field_name} cannot be empty.")
    return normalized


def _coerce_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be an integer.")
    try:
        coerced = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be an integer.") from exc
    return coerced


def _coerce_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a number.")
    try:
        coerced = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a number.") from exc
    return coerced


def load_api_config() -> Dict[str, Any]:
    api_key = (os.getenv("RAPIDAPI_KEY") or os.getenv("X_RAPIDAPI_KEY") or "").strip()
    if not api_key:
        raise ValueError(
            "Missing API key. Set RAPIDAPI_KEY (or X_RAPIDAPI_KEY) in your environment."
        )

    host = (os.getenv("RAPIDAPI_HOST") or RAPIDAPI_HOST).strip()
    path = (os.getenv("RAPIDAPI_PATH") or RAPIDAPI_PATH).strip()

    timeout_raw = (os.getenv("RAPIDAPI_TIMEOUT_SECONDS") or str(DEFAULT_TIMEOUT_SECONDS)).strip()
    timeout_seconds = _coerce_int(timeout_raw, "timeout_seconds")
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be greater than 0.")

    return {
        "api_key": api_key,
        "host": host,
        "path": path,
        "timeout_seconds": timeout_seconds,
    }


def build_query_params(overrides: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    params = deepcopy(DEFAULT_QUERY_PARAMS)
    if overrides:
        for key, value in overrides.items():
            if value is None:
                continue
            params[key] = value

    params["query"] = _require_non_empty_string(params.get("query"), "query")
    params["country"] = _require_non_empty_string(params.get("country"), "country").lower()
    params["lang"] = _require_non_empty_string(params.get("lang"), "lang").lower()

    params["limit"] = _coerce_int(params.get("limit"), "limit")
    if params["limit"] <= 0:
        raise ValueError("limit must be greater than 0.")
    if params["limit"] > 500:
        raise ValueError("limit cannot exceed 500.")

    params["offset"] = _coerce_int(params.get("offset"), "offset")
    if params["offset"] < 0:
        raise ValueError("offset cannot be negative.")

    params["zoom"] = _coerce_int(params.get("zoom"), "zoom")
    if params["zoom"] < 0:
        raise ValueError("zoom cannot be negative.")

    if params.get("lat") in ("", None):
        params.pop("lat", None)
    else:
        params["lat"] = _coerce_float(params.get("lat"), "lat")

    if params.get("lng") in ("", None):
        params.pop("lng", None)
    else:
        params["lng"] = _coerce_float(params.get("lng"), "lng")

    return params


def get_request_headers(api_key: str, host: str) -> Dict[str, str]:
    return {
        "x-rapidapi-key": api_key,
        "x-rapidapi-host": host,
        "Content-Type": "application/json",
    }
