#!/usr/bin/env python3
"""Zero-dependency CLI starter for the RNAcentral Sequences Scraper Apify Actor.

Usage:
    export APIFY_TOKEN="apify_api_..."
    python3 python/fetch_rnacentral.py --query human --max-results 10
    python3 python/fetch_rnacentral.py --query human --max-results 10 --csv sequences.csv
    python3 python/fetch_rnacentral.py --dry-run
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ACTOR_ID = "benthepythondev~rnacentral-sequences-scraper"
API_BASE = "https://api.apify.com/v2"
PRODUCT_URL = "https://apify.com/benthepythondev/rnacentral-sequences-scraper"
TOKEN_URL = "https://console.apify.com/settings/integrations"
DEFAULT_QUERY = "human"
DEFAULT_MAX_RESULTS = 10
MAX_RESULTS_LIMIT = 100
START_EVENT_USD = 0.00005
RESULT_EVENT_USD = 0.0025
DEFAULT_MEMORY_MB = 512
MIN_MEMORY_MB = 512
PREVIEW_CHARS = 40
SHORT_LENGTH = 200
LONG_LENGTH = 1000

RAW_COLUMNS = [
    "url", "description", "md5", "xrefs", "length", "rna_type", "sequence",
    "is_active", "publications", "rnacentral_id", "distinct_databases",
    "count_distinct_organisms", "source", "scraped_at",
]
DERIVED_COLUMNS = [
    "sequence_length", "length_matches_sequence", "has_sequence", "sequence_preview",
    "gc_percent", "md5_valid", "rnacentral_id_valid", "has_xrefs",
    "has_publications", "length_bucket", "query_in_description",
    "records_returned", "unique_ids", "active_records", "total_bases",
    "average_length", "max_length", "rna_type_count", "longest_id",
]
CSV_COLUMNS = RAW_COLUMNS + DERIVED_COLUMNS

MD5_RE = re.compile(r"^[0-9a-f]{32}$")
ID_RE = re.compile(r"^URS[0-9A-F]{10}$")
INT_RE = re.compile(r"^-?\d+$")


def clean_query(value: Any) -> str:
    text = " ".join(str(value or "").split())
    if not text:
        raise ValueError("query must not be empty")
    if len(text) > 200:
        raise ValueError("query must be 200 characters or fewer")
    return text


def build_input(
    query: Optional[str] = DEFAULT_QUERY,
    max_results: int = DEFAULT_MAX_RESULTS,
) -> Dict[str, Any]:
    """Build the Actor input object, keeping only values the input schema accepts."""
    query_clean = clean_query(query)
    try:
        max_int = int(max_results)
    except (TypeError, ValueError):
        max_int = DEFAULT_MAX_RESULTS
    return {
        "query": query_clean,
        "maxResults": max(1, min(MAX_RESULTS_LIMIT, max_int)),
    }


def estimate_cap(actor_input: Dict[str, Any], memory_mb: int = DEFAULT_MEMORY_MB) -> float:
    """Worst-case Free-plan charge: one start event per GB plus one result per record."""
    results = max(0, int(actor_input.get("maxResults", 0) or 0))
    start_events = max(1, math.ceil(int(memory_mb) / 1024))
    return round(start_events * START_EVENT_USD + results * RESULT_EVENT_USD, 6)


def build_run_url(
    max_charge_usd: Optional[float] = None,
    timeout_secs: Optional[int] = None,
    memory_mb: Optional[int] = None,
    api_base: str = API_BASE,
) -> str:
    params: Dict[str, Any] = {}
    if max_charge_usd is not None:
        params["maxTotalChargeUsd"] = f"{float(max_charge_usd):.5f}"
    if timeout_secs is not None:
        params["timeout"] = int(timeout_secs)
    if memory_mb is not None:
        params["memory"] = int(memory_mb)
    query = f"?{urlencode(params)}" if params else ""
    return f"{api_base}/acts/{ACTOR_ID}/run-sync-get-dataset-items{query}"


def clean_text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def to_int(value: Any) -> Optional[int]:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    text = str(value).strip()
    return int(text) if INT_RE.fullmatch(text) else None


def sequence_preview(sequence: Optional[str]) -> Optional[str]:
    if not sequence:
        return None
    if len(sequence) <= PREVIEW_CHARS:
        return sequence
    return sequence[:PREVIEW_CHARS] + "..."


def gc_percent(sequence: Optional[str]) -> Optional[float]:
    if not sequence:
        return None
    upper = sequence.upper()
    gc = upper.count("G") + upper.count("C")
    return round(gc * 100.0 / len(upper), 2)


def length_bucket(length: Optional[int]) -> Optional[str]:
    if length is None:
        return None
    if length < SHORT_LENGTH:
        return "short"
    if length < LONG_LENGTH:
        return "medium"
    return "long"


def run_stats(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    ids = {clean_text(row.get("rnacentral_id")) for row in rows}
    ids.discard("")
    active = sum(1 for row in rows if row.get("is_active") is True)
    lengths = [to_int(row.get("length")) for row in rows]
    lengths = [length for length in lengths if length is not None]
    rna_types = {clean_text(row.get("rna_type")) for row in rows}
    rna_types.discard("")
    longest_id: Optional[str] = None
    longest_length: Optional[int] = None
    for row in rows:
        length = to_int(row.get("length"))
        if length is not None and (longest_length is None or length > longest_length):
            longest_length = length
            longest_id = clean_text(row.get("rnacentral_id")) or None
    return {
        "records_returned": len(rows),
        "unique_ids": len(ids),
        "active_records": active,
        "total_bases": sum(lengths),
        "average_length": round(sum(lengths) / len(lengths), 1) if lengths else None,
        "max_length": max(lengths) if lengths else None,
        "rna_type_count": len(rna_types),
        "longest_id": longest_id,
    }


def normalize_row(
    row: Dict[str, Any],
    query: str = "",
    stats: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Keep every Actor field and add sequence, identifier and run summary fields."""
    out = dict(row)
    raw_sequence = row.get("sequence")
    sequence = raw_sequence.strip() if isinstance(raw_sequence, str) else ""
    sequence = sequence or None
    sequence_length = len(sequence) if sequence is not None else None
    parsed_length = to_int(row.get("length"))
    md5 = clean_text(row.get("md5")).lower()
    rnacentral_id = clean_text(row.get("rnacentral_id"))
    description = clean_text(row.get("description"))
    query_norm = " ".join(str(query or "").split()).lower()
    out["sequence_length"] = sequence_length
    out["length_matches_sequence"] = (
        parsed_length == sequence_length
        if parsed_length is not None and sequence_length is not None
        else None
    )
    out["has_sequence"] = sequence_length is not None
    out["sequence_preview"] = sequence_preview(sequence)
    out["gc_percent"] = gc_percent(sequence)
    out["md5_valid"] = bool(MD5_RE.fullmatch(md5))
    out["rnacentral_id_valid"] = bool(ID_RE.fullmatch(rnacentral_id))
    out["has_xrefs"] = bool(clean_text(row.get("xrefs")))
    out["has_publications"] = bool(clean_text(row.get("publications")))
    out["length_bucket"] = length_bucket(parsed_length)
    out["query_in_description"] = bool(
        query_norm and description and query_norm in description.lower()
    )
    out.update(stats if stats is not None else run_stats([row]))
    return out


def normalize_rows(rows: List[Dict[str, Any]], query: str = "") -> List[Dict[str, Any]]:
    real = [row for row in rows if isinstance(row, dict)]
    stats = run_stats(real)
    return [normalize_row(row, query, stats) for row in real]


def flatten_row(row: Dict[str, Any]) -> Dict[str, Any]:
    return {column: row.get(column) for column in CSV_COLUMNS}


def write_csv(rows: List[Dict[str, Any]], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(flatten_row(row))


def fetch(
    actor_input: Dict[str, Any],
    token: str,
    max_charge_usd: Optional[float] = None,
    timeout_secs: Optional[int] = None,
    memory_mb: Optional[int] = None,
) -> List[Dict[str, Any]]:
    url = build_run_url(max_charge_usd=max_charge_usd, timeout_secs=timeout_secs, memory_mb=memory_mb)
    body = json.dumps(actor_input).encode("utf-8")
    request = Request(
        url, data=body, method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "starter-rnacentral-sequences-scraper/1.0",
        },
    )
    try:
        with urlopen(request, timeout=600) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify API returned HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach the Apify API: {exc.reason}") from exc
    if not isinstance(payload, list):
        raise RuntimeError(f"Unexpected response from the Apify API: {str(payload)[:500]}")
    return payload


def summarize(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return "0 RNAcentral records returned"
    stats = run_stats(rows)
    average = stats["average_length"] if stats["average_length"] is not None else "unknown"
    return (
        f"{len(rows)} RNAcentral record(s): {stats['active_records']} active, "
        f"{stats['unique_ids']} unique ID(s), {stats['rna_type_count']} RNA type(s), "
        f"{stats['total_bases']} nt total, average length {average}"
    )


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch RNAcentral sequence records with the RNAcentral Sequences Scraper Apify Actor.",
        epilog=f"Actor page: {PRODUCT_URL}",
    )
    parser.add_argument("--query", default=DEFAULT_QUERY, help="Search text sent as query (default human)")
    parser.add_argument("--max-results", type=int, default=DEFAULT_MAX_RESULTS, help="Maximum records, 1-100 (default 10)")
    parser.add_argument("--max-charge", type=float, default=None, help="Apify maxTotalChargeUsd cap; defaults to the computed worst case")
    parser.add_argument("--timeout", type=int, default=None, help="Apify run timeout in seconds")
    parser.add_argument("--memory", type=int, default=DEFAULT_MEMORY_MB, help="Apify run memory in MB (minimum 512, default 512)")
    parser.add_argument("--token", default=None, help="Apify token (default: APIFY_TOKEN environment variable)")
    parser.add_argument("--output", default=None, help="Write the full JSON rows to this file")
    parser.add_argument("--csv", dest="csv_path", default=None, help="Write a flat CSV to this file")
    parser.add_argument("--dry-run", action="store_true", help="Print the request without calling Apify")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    if args.memory < MIN_MEMORY_MB:
        print(f"Input error: --memory must be at least {MIN_MEMORY_MB}", file=sys.stderr)
        return 2
    if args.timeout is not None and args.timeout <= 0:
        print("Input error: --timeout must be greater than 0", file=sys.stderr)
        return 2
    try:
        payload = build_input(query=args.query, max_results=args.max_results)
    except ValueError as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    computed_cap = estimate_cap(payload, args.memory)
    cap = args.max_charge if args.max_charge is not None else computed_cap
    if cap <= 0:
        print("Input error: --max-charge must be greater than 0", file=sys.stderr)
        return 2
    url = build_run_url(max_charge_usd=cap, timeout_secs=args.timeout, memory_mb=args.memory)
    if args.dry_run:
        print(json.dumps({
            "url": url, "input": payload,
            "max_total_charge_usd": cap, "estimated_max_charge_usd": computed_cap,
        }, indent=2))
        return 0
    token = args.token or os.environ.get("APIFY_TOKEN", "")
    if not token:
        print(f"Missing APIFY_TOKEN. Get a free token at {TOKEN_URL} and export APIFY_TOKEN.", file=sys.stderr)
        return 2
    try:
        rows = fetch(payload, token, max_charge_usd=cap, timeout_secs=args.timeout, memory_mb=args.memory)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    normalized = normalize_rows(rows, payload["query"])
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            json.dump(normalized, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
    if args.csv_path:
        write_csv(normalized, args.csv_path)
    if args.output or args.csv_path:
        print(summarize(normalized), file=sys.stderr)
        if args.output:
            print(f"JSON: {args.output}", file=sys.stderr)
        if args.csv_path:
            print(f"CSV: {args.csv_path}", file=sys.stderr)
    else:
        print(json.dumps(normalized, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
