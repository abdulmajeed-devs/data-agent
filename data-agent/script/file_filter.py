from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List
from urllib.parse import urlparse


def normalize_website(value: Any) -> str:
    if not isinstance(value, str):
        return ""

    text = value.strip().lower()
    if not text:
        return ""

    candidate = text if "://" in text else f"https://{text}"
    parsed = urlparse(candidate)

    netloc = parsed.netloc.lower().strip()
    host = netloc.split("@")[-1].split(":")[0]
    if not host:
        return ""

    if host.startswith("www."):
        host = host[4:]

    return host


def trim_website_to_root_url(value: Any) -> str:
    if not isinstance(value, str):
        return ""

    text = value.strip().lower()
    if not text:
        return ""

    candidate = text if "://" in text else f"https://{text}"
    parsed = urlparse(candidate)

    netloc = parsed.netloc.lower().strip()
    host = netloc.split("@")[-1].split(":")[0]
    if not host:
        return ""

    return f"https://{host}"


def normalize_phone(value: Any) -> str:
    if not isinstance(value, str):
        return ""

    text = value.strip()
    if not text:
        return ""

    keep_plus = text.startswith("+")
    digits_only = re.sub(r"\D", "", text)
    if not digits_only:
        return ""

    if keep_plus:
        return f"+{digits_only}"

    if digits_only.startswith("00"):
        return f"+{digits_only[2:]}"

    return digits_only


def _normalize_for_fingerprint(value: Any) -> Any:
    if isinstance(value, dict):
        normalized_dict: Dict[str, Any] = {}
        for key in sorted(value.keys(), key=lambda item: str(item)):
            key_text = str(key)
            item = value[key]

            if key_text == "website":
                normalized_dict[key_text] = normalize_website(item)
            elif key_text == "phone_number":
                normalized_dict[key_text] = normalize_phone(item)
            else:
                normalized_dict[key_text] = _normalize_for_fingerprint(item)

        return normalized_dict

    if isinstance(value, list):
        return [_normalize_for_fingerprint(item) for item in value]

    if isinstance(value, str):
        return value.strip()

    if isinstance(value, (int, float, bool)) or value is None:
        return value

    return str(value)


def _record_fingerprint(record: Any) -> str:
    normalized = _normalize_for_fingerprint(record)
    serialized = json.dumps(
        normalized,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def dedupe_records(records: List[Any]) -> Dict[str, Any]:
    if not isinstance(records, list):
        raise ValueError("records must be a list.")

    seen_websites = set()
    seen_phones = set()
    seen_fingerprints = set()

    unique_records: List[Any] = []
    removed_by_website = 0
    removed_by_phone_number = 0
    removed_by_fingerprint = 0

    for record in records:
        website = ""
        phone_number = ""
        record_to_save = record

        if isinstance(record, dict):
            website = normalize_website(record.get("website"))
            if website and website in seen_websites:
                removed_by_website += 1
                continue

            phone_number = normalize_phone(record.get("phone_number"))
            if phone_number and phone_number in seen_phones:
                removed_by_phone_number += 1
                continue

            record_to_save = dict(record)
            trimmed_website = trim_website_to_root_url(record.get("website"))
            record_to_save["website"] = trimmed_website or None

        fingerprint = _record_fingerprint(record)
        if fingerprint in seen_fingerprints:
            removed_by_fingerprint += 1
            continue

        seen_fingerprints.add(fingerprint)
        if website:
            seen_websites.add(website)
        if phone_number:
            seen_phones.add(phone_number)

        unique_records.append(record_to_save)

    raw_count = len(records)
    deduped_count = len(unique_records)

    return {
        "records": unique_records,
        "stats": {
            "raw_count": raw_count,
            "deduped_count": deduped_count,
            "removed_count": raw_count - deduped_count,
            "removed_by_website": removed_by_website,
            "removed_by_phone_number": removed_by_phone_number,
            "removed_by_fingerprint": removed_by_fingerprint,
        },
    }
