---
name: rnacentral-sequences-scraper-starter
description: Fetch RNAcentral RNA sequence records with the RNAcentral Sequences Scraper Apify Actor. Returns one structured row per RNA record with url, description, md5, xrefs, length, rna_type, sequence, is_active, publications, rnacentral_id, distinct_databases, count_distinct_organisms, source and scraped_at, plus starter fields (sequence_length, length_matches_sequence, has_sequence, sequence_preview, gc_percent, md5_valid, rnacentral_id_valid, has_xrefs, has_publications, length_bucket, query_in_description, records_returned, unique_ids, active_records, total_bases, average_length, max_length, rna_type_count, longest_id). Use for RNAcentral sequence exports, RNA type and length lookups, GC content checks, CSV or JSON exports and coding-agent data pulls. No RNAcentral key needed.
---

# RNAcentral Sequences Scraper Starter

## What this skill does

This skill runs the public [RNAcentral Sequences Scraper Apify Actor](https://apify.com/benthepythondev/rnacentral-sequences-scraper) and returns one structured row per RNAcentral record. Each row carries the RNAcentral ID, description, MD5, full RNA sequence, length, RNA type, activity flag, xrefs and publications URLs, organism count, source label and scrape timestamp, plus starter fields for sequence checks, GC content, identifier validity, length buckets and run summary metrics. The Actor reads the public [RNAcentral REST API](https://docs.rnacentral.org/api), so no RNAcentral key, login or browser is needed; only a free Apify token.

Use it when a task asks for RNAcentral sequence records, RNA type and length lists, GC content screening, sequence MD5 and identifier checks, a CSV or JSON export, or a scheduled RNAcentral record pull. Do not treat the `query` input as a text search over all of RNAcentral: live probes on 2026-12-16 showed the REST endpoint returned the same first records for different search strings.

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/settings/integrations) and export it as `APIFY_TOKEN`.
2. Run the bundled starter from this repository:

```bash
python3 python/fetch_rnacentral.py --query human --max-results 10 --csv sequences.csv
```

3. Or call the Actor directly:

```bash
curl -sS -X POST "https://api.apify.com/v2/acts/benthepythondev~rnacentral-sequences-scraper/run-sync-get-dataset-items?maxTotalChargeUsd=0.00755&memory=512" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"human","maxResults":3}'
```

## Inputs

| Field | Type | Notes |
| --- | --- | --- |
| `query` | string | Text passed as the Actor `query` input, 1 to 200 characters. Default `human` |
| `maxResults` | integer | 1 to 100 in the starter, 1 to 1000 in the Actor schema. Default 10 in the starter. Pages above 100 can time out upstream |

## Output fields

| Field | Meaning |
| --- | --- |
| `rnacentral_id`, `url` | RNAcentral URS identifier and API URL for the record |
| `md5` | MD5 hash of the uppercase DNA version of the sequence |
| `sequence`, `length` | Full uppercase RNA sequence (A, C, G, U) and reported length in nucleotides |
| `rna_type`, `description` | RNA type such as `rRNA`, `tRNA` or `ncRNA`, and description text |
| `is_active`, `publications`, `xrefs` | Activity flag and URLs for publications and cross-references |
| `distinct_databases`, `count_distinct_organisms` | Upstream database field (`null` when empty) and organism count |
| `source`, `scraped_at` | `RNAcentral` and ISO 8601 UTC extraction timestamp |
| `sequence_length`, `length_matches_sequence`, `has_sequence` | Sequence string length, whether it equals `length`, and presence flag |
| `sequence_preview`, `gc_percent` | First 40 bases plus `...` when longer, and G plus C percentage rounded to two decimals |
| `md5_valid`, `rnacentral_id_valid` | Format checks for the MD5 and URS identifier |
| `has_xrefs`, `has_publications` | Boolean presence flags for the xrefs and publications URLs |
| `length_bucket` | `short` under 200 nt, `medium` from 200 to 999 nt, `long` at 1000 nt or more |
| `query_in_description` | True when the query text appears in `description` case-insensitively |
| `records_returned`, `unique_ids`, `active_records` | Run summary counts repeated on each row |
| `total_bases`, `average_length`, `max_length` | Run summary length values |
| `rna_type_count`, `longest_id` | Distinct RNA type count and the ID of the first longest record |

## Cost rule

The Free Apify plan charges $0.0025 per result ($2.50 per 1,000 results) plus a $0.00005 Actor Start event for each GB of memory (minimum one event). Gold plans pay $0.002 per result and $0.00004 per start event. Pass `maxTotalChargeUsd` (the starter computes the worst case as `ceil(memory / 1024) * $0.00005 + maxResults * $0.0025`), inspect the request with `--dry-run` before spending, and use `memory=512` so the start event is charged once.

## Files

- `python/fetch_rnacentral.py` and `node/fetch_rnacentral.mjs`: zero-dependency CLIs with `--query`, `--max-results`, `--dry-run`, `--output` and `--csv`
- `examples/sample-input.json` and `examples/sample-output.json`: real input and output from public run `i6uMg2mLhh1NvnaWr`
- `docs/starter-research.md`: live pricing, competitor comparison, source limits and verification notes
- `llms.txt`: compact repository map
