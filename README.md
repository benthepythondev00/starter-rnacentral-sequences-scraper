# RNAcentral Sequences Scraper Starter: Python and Node.js CLI for RNA Sequence Records

Run the [RNAcentral Sequences Scraper Apify Actor](https://apify.com/benthepythondev/rnacentral-sequences-scraper) from a terminal with zero third-party dependencies. Query the public [RNAcentral REST API](https://docs.rnacentral.org/api) and get structured rows with RNAcentral ID, description, MD5, sequence, length, RNA type, activity flag, xrefs URL, publications URL and organism count. Python 3.9+ and Node.js 18+ clients share the same flags, validation, worst-case spending cap, dry run and CSV export. You only need a free Apify API token. No RNAcentral login or key is required.

Last verified: December 16, 2026.

## Quick start

1. Create a free Apify account and copy an API token from [Apify Console - API and Integrations](https://console.apify.com/settings/integrations). The Apify Free plan includes a monthly usage credit (see [Apify pricing](https://apify.com/pricing)).
2. Export the token in your shell:

```bash
export APIFY_TOKEN="apify_api_..."
```

3. Fetch the first 10 RNA records with Python:

```bash
python3 python/fetch_rnacentral.py --query human --max-results 10
```

4. Run the same request with Node.js 18+:

```bash
node node/fetch_rnacentral.mjs --query human --max-results 10
```

Both commands print a JSON array of RNA records. Add `--csv sequences.csv` for a spreadsheet file, or `--output sequences.json` to save the rows.

### curl equivalent

```bash
curl -sS -X POST "https://api.apify.com/v2/acts/benthepythondev~rnacentral-sequences-scraper/run-sync-get-dataset-items?maxTotalChargeUsd=0.00755&memory=512" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"human","maxResults":3}'
```

## How does the query work?

The Actor calls `https://rnacentral.org/api/v1/rna/?search=<query>&page_size=<maxResults>` and returns the rows from one page. Two limits are worth knowing before you raise the row count:

- The REST endpoint does not filter on `search` in live probes on December 16, 2026. Requests with `search=human`, `search=Homo sapiens`, `search=Escherichia coli`, `search=tRNA` and a nonsense string all returned the same first records (`URS0004123D1C`, `URS0004123D1B`). The `query` input is passed through for the Actor contract, and the starter adds `query_in_description` so you can see which returned rows mention your text. Do not treat a run as a full-text search over all of RNAcentral.
- RNAcentral recommends at most 100 entries per page. A live probe with `page_size=150` returned HTTP 504 after 149 seconds, while `page_size=100` returned 100 rows in 66 seconds. The Actor schema accepts `maxResults` from 1 to 1000, but this starter clamps `--max-results` to 1 through 100 and defaults to 10.

To filter by sequence length, MD5 or external ID, call the RNAcentral API directly with `min_length`, `max_length`, `length`, `md5` or `external_id`, or use the bulk downloads linked from the [RNAcentral API docs](https://docs.rnacentral.org/api).

When the upstream request fails after retries, the Actor fails the run instead of writing a sentinel row. The starter exits with code 1 and prints the API error.

## What is included

| File | Purpose |
| --- | --- |
| `python/fetch_rnacentral.py` | Zero-dependency Python CLI for `run-sync-get-dataset-items`, with JSON and CSV output |
| `node/fetch_rnacentral.mjs` | Zero-dependency Node.js 18+ ESM CLI with the same flags |
| `examples/sample-input.json` | Ready input for the default query with 3 records |
| `examples/sample-output.json` | Three real rows from public Actor run `i6uMg2mLhh1NvnaWr` on December 16, 2026 (dataset `8Ofr181a3qHIfgrzc`), with starter derived fields |
| `tests/test_starter.py` | Offline tests for input mapping, cost caps, sequence and identifier fields, CSV output and both CLIs in dry-run mode |
| `docs/starter-research.md` | Live pricing, competitor comparison, source limits and verification notes |
| `schema/input-schema.json` | Input schema copied from the Actor package |
| `schema/dataset-schema.json` | Dataset view schema copied from the Actor package |
| `schema/output-schema.json` | Output schema copied from the Actor package |
| `schema/actor-snapshot.json` | Live Actor identity, per-plan pricing and sample run snapshot |
| `skills/rnacentral-sequences-scraper-starter/SKILL.md` | Agent Skill for coding assistants |
| `llms.txt` | Short machine-readable map for coding agents |

## CLI options

| Option | Python | Node.js | Description |
| --- | --- | --- | --- |
| Query | `--query human` | `--query human` | Text passed as the Actor `query` input, 1 to 200 characters (default: `human`). |
| Max results | `--max-results 10` | `--max-results 10` | Maximum records per run, 1 to 100 (default: 10). The Actor schema allows 1000, but pages above 100 can time out upstream. |
| Spending cap | `--max-charge 0.05` | `--max-charge 0.05` | Sent as Apify `maxTotalChargeUsd`. Default: computed worst case from `maxResults` and memory. |
| Timeout | `--timeout 120` | `--timeout 120` | Apify run timeout in seconds. |
| Memory | `--memory 512` | `--memory 512` | Apify run memory in MB (minimum 512, default 512, keeps `apify-actor-start` at one event). |
| JSON file | `--output sequences.json` | `--output sequences.json` | Write full rows to a file. |
| CSV file | `--csv sequences.csv` | `--csv sequences.csv` | Write the flat sequence table. |
| Dry run | `--dry-run` | `--dry-run` | Print the exact request, input and charge cap without calling Apify. |

Examples:

```bash
# Ten records saved as CSV
python3 python/fetch_rnacentral.py --query human --max-results 10 --csv sequences.csv

# Twenty five records with Node.js, saved to JSON
node node/fetch_rnacentral.mjs --query human --max-results 25 --output sequences.json

# Inspect the request and spending cap before running
python3 python/fetch_rnacentral.py --query human --max-results 3 --dry-run
```

## Output fields

Every row keeps the Actor fields:

| Field | Meaning |
| --- | --- |
| `url` | RNAcentral API URL for the sequence record |
| `description` | RNA description including organism or source when available |
| `md5` | MD5 hash of the uppercase DNA version of the sequence |
| `xrefs` | URL of the record cross-references endpoint |
| `length` | Sequence length in nucleotides as reported by RNAcentral |
| `rna_type` | RNA type such as `rRNA`, `tRNA`, `ncRNA`, `tmRNA`, `SRP_RNA` or `RNase_P_RNA` |
| `sequence` | Full uppercase RNA sequence string (A, C, G, U) |
| `is_active` | True when the RNAcentral record is active |
| `publications` | URL of the record publications endpoint |
| `rnacentral_id` | RNAcentral URS identifier, such as `URS0004123D1C` |
| `distinct_databases` | Upstream field; `null` when RNAcentral returns an empty value |
| `count_distinct_organisms` | Number of organisms associated with the sequence |
| `source` | Always `RNAcentral` |
| `scraped_at` | ISO 8601 UTC extraction timestamp |

The starter keeps every Actor field and adds derived fields:

| Field | Rule |
| --- | --- |
| `sequence_length` | Length of the trimmed `sequence` string, or `null` when missing |
| `length_matches_sequence` | True when numeric `length` equals `sequence_length`, `null` when either is missing |
| `has_sequence` | True when a non-empty sequence is present |
| `sequence_preview` | First 40 characters of the sequence plus `...` when longer, else the whole sequence or `null` |
| `gc_percent` | Percentage of G and C bases in the sequence, rounded to two decimals, or `null` |
| `md5_valid` | True when `md5` is 32 lowercase hex characters |
| `rnacentral_id_valid` | True when `rnacentral_id` matches `URS` plus 10 uppercase hex characters |
| `has_xrefs` | True when the xrefs URL is present |
| `has_publications` | True when the publications URL is present |
| `length_bucket` | `short` under 200 nt, `medium` from 200 to 999 nt, `long` at 1000 nt or more, or `null` |
| `query_in_description` | True when the query text appears in `description` case-insensitively |

Each row also carries the same run summary fields:

| Field | Meaning |
| --- | --- |
| `records_returned` | Number of RNA rows in the run |
| `unique_ids` | Number of distinct non-empty `rnacentral_id` values in the run |
| `active_records` | Number of rows whose `is_active` value is true |
| `total_bases` | Sum of numeric `length` values across rows |
| `average_length` | Mean of numeric `length` values rounded to one decimal, or `null` |
| `max_length` | Longest numeric `length` in the run, or `null` |
| `rna_type_count` | Number of distinct non-empty `rna_type` values |
| `longest_id` | `rnacentral_id` of the first longest record, or `null` |

The CSV column order is: `url, description, md5, xrefs, length, rna_type, sequence, is_active, publications, rnacentral_id, distinct_databases, count_distinct_organisms, source, scraped_at, sequence_length, length_matches_sequence, has_sequence, sequence_preview, gc_percent, md5_valid, rnacentral_id_valid, has_xrefs, has_publications, length_bucket, query_in_description, records_returned, unique_ids, active_records, total_bases, average_length, max_length, rna_type_count, longest_id`.

## Real output

These rows came from a live run on December 16, 2026 (run `i6uMg2mLhh1NvnaWr`, build `1.0.1`) with input `{"query":"human","maxResults":3}`. The run SUCCEEDED and returned 3 rows with 6176 total nucleotides, average length 2058.7 and 2 RNA types.

| `rnacentral_id` | `rna_type` | `length` | `gc_percent` | `description` |
| --- | --- | --- | --- | --- |
| URS0004123D1C | rRNA | 2911 | 47.54 | human gut metagenome Bacterial large subunit ribosomal RNA |
| URS0004123D1B | rRNA | 2919 | 50.7 | Pediococcus pentosaceus Bacterial large subunit ribosomal RNA |
| URS0004123D1A | tmRNA | 346 | 45.95 | uncultured Coprococcus sp. transfer-messenger RNA |

## Cost and spending caps

The Actor uses pay-per-event pricing with no monthly fee. On the Apify Free plan each default dataset result costs `$0.0025` (`$2.50` per 1,000 results) and each `apify-actor-start` event costs `$0.00005`. Higher plans get lower event prices:

| Event | Free | Bronze | Silver | Gold |
| --- | --- | --- | --- | --- |
| `apify-actor-start` | $0.00005 | $0.000045 | $0.0000425 | $0.00004 |
| `apify-default-dataset-item` | $0.0025 | $0.00225 | $0.002125 | $0.002 |

The CLI computes a worst-case Free-plan cap: `ceil(memory / 1024) * $0.00005 + maxResults * $0.0025`. For 3 results and `memory=512`, that is `$0.00755`. For 10 results it is `$0.02505`. For 100 results it is `$0.25005`. The cap is passed as `maxTotalChargeUsd` so a run cannot spend more than expected. `memory=512` keeps the start event at one event; larger memory raises the number of start events.

## Data quality notes

- RNAcentral sequences are uppercase and use only A, C, G and U. All 100 rows checked on December 16, 2026 had `length` equal to the sequence string length and a 32-character lowercase hex MD5.
- `distinct_databases` was an empty string in all 100 upstream rows checked, so the Actor returns `null`. Use `count_distinct_organisms` and `rna_type` for grouping instead.
- The `query` input is not a filter on the current REST endpoint. Use `query_in_description` to see whether a returned description contains your text, and use the upstream API filters or bulk downloads for exact sequence lookups.
- RNAcentral asks automated clients to stay below 30 requests per minute on `/api/v1/rna/` and suggests no more than one request every 2 seconds. Run small batches and avoid tight polling loops.
- Deduplicate rows by `rnacentral_id` or `md5` before loading them into a warehouse.
- RNAcentral data are available under the Creative Commons Zero license (CC0). Preserve source attribution and identifiers when redistributing rows.

## Who is this for?

Bioinformatics and RNA researchers building sequence inventories, data engineers loading RNAcentral records into a warehouse, analysts comparing RNA types and lengths, and coding agents that need a small reproducible RNAcentral pull with an explicit cost cap. It suits one-off exports and scheduled checks of current records.

## FAQ

### Does it need an RNAcentral login or API key?

No. The Actor reads the public RNAcentral REST API and needs only a free Apify API token. No RNAcentral account, key or browser is required.

### What fields does each row contain?

`url`, `description`, `md5`, `xrefs`, `length`, `rna_type`, `sequence`, `is_active`, `publications`, `rnacentral_id`, `distinct_databases`, `count_distinct_organisms`, `source` and `scraped_at`, plus the starter fields `sequence_length`, `length_matches_sequence`, `has_sequence`, `sequence_preview`, `gc_percent`, `md5_valid`, `rnacentral_id_valid`, `has_xrefs`, `has_publications`, `length_bucket`, `query_in_description` and the run summary fields.

### Is the query a text search over RNAcentral?

Not on the current REST endpoint. The Actor passes `query` as the `search` parameter, and live probes showed the endpoint returned the same first records for different search strings. Treat the run as a slice of the current RNAcentral record order and use `query_in_description` to check matches in the returned descriptions.

### How many rows can one run return?

The Actor accepts `maxResults` from 1 to 1000. This starter clamps `--max-results` to 1 through 100 because RNAcentral recommends at most 100 entries per page and a 150-row page timed out with HTTP 504 during checks. Start with the default 10 rows.

### How much does a run cost?

On the Free plan, `$0.00005` per Actor start event (one event per GB of memory, minimum one) plus `$0.0025` per result. Three rows at `memory=512` cost at most `$0.00755`. Preview the request and cap with `--dry-run` before running.

### Why did a run return no rows or fail?

The Actor fails the run when the upstream request fails after retries or returns no matching records. Check that RNAcentral is reachable, lower `maxResults`, and retry after a short wait. The Actor Start event is still charged on a failed run.

### Can I filter by sequence length, MD5 or external ID?

Yes, call the RNAcentral REST API directly with `min_length`, `max_length`, `length`, `md5` or `external_id`, as documented at [docs.rnacentral.org/api](https://docs.rnacentral.org/api). The Actor input exposes only `query` and `maxResults`.

### Can I export to CSV or Excel?

Yes. Add `--csv sequences.csv` to either CLI, or download the Apify dataset as CSV, Excel, XML or JSON from the Apify Console and API. The full `sequence` field is kept in the CSV; use `sequence_preview` for compact review.

### Can I schedule it?

Yes. Save an Apify task with your `query` and `maxResults`, then run it on a schedule from Apify.

### Can I use the output commercially?

RNAcentral data are available under the Creative Commons Zero license (CC0), as stated on [rnacentral.org](https://rnacentral.org/help). Preserve RNAcentral attribution and identifiers, and verify consequential biological claims against the source record. The starter code itself is MIT licensed.

## Attribution and data source

- Apify Actor: [RNAcentral Sequences Scraper](https://apify.com/benthepythondev/rnacentral-sequences-scraper)
- Data source: [RNAcentral](https://rnacentral.org/) and the [RNAcentral REST API docs](https://docs.rnacentral.org/api)
- Independent MIT-licensed starter, not an official RNAcentral or Apify product.
