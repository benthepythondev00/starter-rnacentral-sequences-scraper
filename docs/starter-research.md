# RNAcentral Sequences Scraper starter: research and verification notes

Checked on 2026-12-16 against the live Apify Store API, the Actor package in this repository, the RNAcentral REST API docs and a real Actor run.

## Product facts

- Actor: `benthepythondev/rnacentral-sequences-scraper` (id `n43aczjQRwyJevAl1`), page https://apify.com/benthepythondev/rnacentral-sequences-scraper
- Live title: "RNAcentral Sequences Scraper"
- Live stats at check time: 124 total runs, 2 total users, 1 user in the last 30 days, 29 SUCCEEDED and 0 failed public runs in the last 30 days, 0 reviews, public and not deprecated
- Input schema: `query` (string, default and prefill `human`) and `maxResults` (integer, 1 to 1000, default and prefill 3)
- Output: one row per RNAcentral record with `url`, `description`, `md5`, `xrefs`, `length`, `rna_type`, `sequence`, `is_active`, `publications`, `rnacentral_id`, `distinct_databases`, `count_distinct_organisms`, `source` (`RNAcentral`) and `scraped_at`
- Sample run: `run-sync-get-dataset-items` on 2026-12-16 with `{"query":"human","maxResults":3}` returned 3 rows in run `i6uMg2mLhh1NvnaWr` (dataset `8Ofr181a3qHIfgrzc`, build `1.0.1`, SUCCEEDED). `examples/sample-output.json` keeps those rows with starter derived fields added.

### Live pricing (pay per event, per plan)

| Event | Free | Bronze | Silver | Gold |
| --- | --- | --- | --- | --- |
| `apify-actor-start` | $0.00005 | $0.000045 | $0.0000425 | $0.00004 |
| `apify-default-dataset-item` | $0.0025 | $0.00225 | $0.002125 | $0.002 |

The Store API lists four tiers for this Actor at check time. The Free plan price is $2.50 per 1,000 results. The Gold plan price is $2.00 per 1,000 results. The Actor package pricing file also defines Platinum and Diamond tiers, which are not shown by the Store API response.

## Competitor comparison (Apify Store, checked 2026-12-16)

No other RNAcentral Actor exists on the Store at check time. The closest bioinformatics and sequence listings are:

| Actor | Pricing (pay per event) | Users | Rating |
| --- | --- | --- | --- |
| https://apify.com/azureblue/ncbi-gene-scraper | $0.0075 per dataset item | 3 | no reviews |
| https://apify.com/slavako/uniprot-protein-sequence-intel | $0.003 start + $0.001 per protein record + $0.002 per enriched FASTA record | 2 | no reviews |
| https://apify.com/jumblemog/sequence-alignment-tree | $0.00005 start + $0.01 per alignment | 2 | no reviews |
| https://apify.com/benthepythondev/uniprot-proteins-scraper | $0.00005 start + $0.002 per result | 2 | no reviews |
| https://apify.com/researchdata/uniprot-protein-lookup | $0.00005 start + $0.002 per result | 2 | no reviews |
| https://apify.com/parseforge/genomics-variants-pack-scraper | $0.021 per result-item | 2 | no reviews |
| https://apify.com/benthepythondev/rnacentral-sequences-scraper (this Actor) | $0.00005 start + $0.0025 per result | 2 | no reviews |

Bioinformatics listings on the Store have 2 to 3 users each and no reviews. At the same result price, this Actor returns the full RNA sequence and identifiers; the starter's differentiator is a runnable first command with an explicit spending cap and verified source limits.

## Customer voice

No public reviews exist for the RNAcentral or compared bioinformatics Actors at check time, so no review quotes are claimed here. The platform-wide buyer feedback recorded in the Apify playbook is that buyers value clean data without proxy trouble, per-run spending caps and easy API or n8n use, and dislike costs that climb at scale and plan limits they were not told about. This starter leads with a default spending cap, JSON and CSV exports and plain statements about limits.

## Source behavior verified on 2026-12-16

The Actor package reads `GET https://rnacentral.org/api/v1/rna/?search={query}&page_size={maxResults}` with a descriptive user agent, no login and no proxy. It maps the first page of `results` to the output fields above.

- **`search` is not filtering the REST endpoint.** Probes with `search=human`, `search=Homo sapiens`, `search=Escherichia coli`, `search=SARS-CoV-2`, `search=tRNA` and a nonsense string all returned the same first records (`URS0004123D1C`, `URS0004123D1B`). Omitting `search` returned the same rows. Keep treating a run as a slice of the current RNAcentral record order, not as a text search. RNAcentral text search lives on the website, while REST filters such as `min_length`, `max_length`, `length`, `md5` and `external_id` work: `min_length=100&max_length=200` returned records of length 127 and 104.
- **Page size above 100 times out.** RNAcentral docs say to request no more than 100 entries per page because larger pages are slower. A probe with `page_size=150` returned HTTP 504 after 149.5 seconds. A probe with `page_size=100` returned 100 rows HTTP 200 in 65.7 seconds. The Actor accepts `maxResults` up to 1000 and sends it straight as `page_size`, so the starter clamps `--max-results` to 1 through 100 and defaults to 10.
- **Rate limits and etiquette.** RNAcentral docs list 5 requests per second per IP for most endpoints and 30 requests per minute per IP for `/api/v1/rna/`, and suggest no more than one request every 2 seconds with a descriptive User-Agent and `Retry-After` support on HTTP 429. The starter makes one synchronous Actor run per call.
- **Field invariants on 100 live rows.** Every `rnacentral_id` matched `^URS[0-9A-F]{10}$`, every `md5` was 32 lowercase hex characters, sequences used only A, C, G and U, `length` equaled the sequence string length for 100 of 100 rows, and `is_active` was true for all 100. `distinct_databases` was an empty string on all 100 rows, which the Actor turns into `null`. Observed RNA types were `RNase_P_RNA`, `SRP_RNA`, `ncRNA`, `rRNA`, `tRNA` and `tmRNA`.
- **Licence.** The RNAcentral site footer states that all RNAcentral data are available under the Creative Commons Zero license (CC0). Preserve RNAcentral attribution and identifiers when redistributing rows.

## Why a starter for this Actor

- Scientists and data engineers looking for RNA records want a runnable first command, not a blank notebook. This starter makes the first successful output one command: export an Apify token, run one Python or Node.js file, get rows.
- The Actor needs no RNAcentral credentials, so the starter stays a thin, honest client: input validation, a worst-case spending cap, dry-run preview, JSON and CSV output.
- The starter is MIT-licensed, links only to Apify-native pages and RNAcentral itself, and adds a `SKILL.md` and `llms.txt` so coding agents can discover the repository.

## What the starter adds beyond the raw Actor

| Derived field | Rule |
| --- | --- |
| `sequence_length` | Length of the trimmed `sequence` string, or `null` when missing |
| `length_matches_sequence` | True when numeric `length` equals `sequence_length`, `null` when either is missing |
| `has_sequence` | True when a non-empty sequence is present |
| `sequence_preview` | First 40 characters of the sequence plus `...` when longer, else the whole sequence or `null` |
| `gc_percent` | Percentage of G and C bases in the sequence, rounded to two decimals, or `null` |
| `md5_valid` | True when `md5` is 32 lowercase hex characters |
| `rnacentral_id_valid` | True when `rnacentral_id` matches `URS` plus 10 uppercase hex characters |
| `has_xrefs`, `has_publications` | Boolean presence flags for the xrefs and publications URLs |
| `length_bucket` | `short` under 200 nt, `medium` from 200 to 999 nt, `long` at 1000 nt or more, or `null` |
| `query_in_description` | True when the query text appears in `description` case-insensitively |
| `records_returned`, `unique_ids`, `active_records` | Run summary counts repeated on each row |
| `total_bases`, `average_length`, `max_length` | Run summary length values; `average_length` is rounded to one decimal |
| `rna_type_count`, `longest_id` | Distinct non-empty `rna_type` count and the `rnacentral_id` of the first longest record |

The CLI computes a worst-case Free-plan `maxTotalChargeUsd` cap as `ceil(memory / 1024) * $0.00005 + maxResults * $0.0025`, sets `memory=512` so the start event is one event, rejects memory below 512 MB and empty queries, and supports JSON and flat CSV output.

## Data notes from the live run

- The three live rows were `URS0004123D1C` (rRNA, 2911 nt, GC 47.54%), `URS0004123D1B` (rRNA, 2919 nt, GC 50.7%) and `URS0004123D1A` (tmRNA, 346 nt, GC 45.95%). Total length 6176 nt, average 2058.7 nt, longest `URS0004123D1B`.
- With query `human`, only the first row's description contains `human`, which is why `query_in_description` is true for one of three rows.
- The Actor fails a run instead of writing a sentinel row when the upstream request fails after retries. The Actor Start event is still charged on a failed run.

## Verified commands

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
python3 python/fetch_rnacentral.py --query human --max-results 3 --dry-run
node node/fetch_rnacentral.mjs --query human --max-results 3 --dry-run
```

## Sources

- https://apify.com/benthepythondev/rnacentral-sequences-scraper
- https://apify.com/benthepythondev/rnacentral-sequences-scraper.md
- https://api.apify.com/v2/acts/n43aczjQRwyJevAl1
- https://docs.rnacentral.org/api
- https://docs.rnacentral.org/searching-rnacentral.html
- https://rnacentral.org/api/v1/rna/?search=human&page_size=3
- https://rnacentral.org/help
- https://docs.apify.com/api/v2
- https://docs.apify.com/platform/actors/monetize/pay-per-event
