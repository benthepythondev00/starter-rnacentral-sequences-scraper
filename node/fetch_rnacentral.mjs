#!/usr/bin/env node
// Zero-dependency Node.js 18+ CLI starter for the RNAcentral Sequences Scraper Apify Actor.
//
// Usage:
//   export APIFY_TOKEN="apify_api_..."
//   node node/fetch_rnacentral.mjs --query human --max-results 10
//   node node/fetch_rnacentral.mjs --query human --max-results 10 --csv sequences.csv
//   node node/fetch_rnacentral.mjs --dry-run

import { writeFile } from "node:fs/promises";

const ACTOR_ID = "benthepythondev~rnacentral-sequences-scraper";
const API_BASE = "https://api.apify.com/v2";
const PRODUCT_URL = "https://apify.com/benthepythondev/rnacentral-sequences-scraper";
const TOKEN_URL = "https://console.apify.com/settings/integrations";
const DEFAULT_QUERY = "human";
const DEFAULT_MAX_RESULTS = 10;
const MAX_RESULTS_LIMIT = 100;
const START_EVENT_USD = 0.00005;
const RESULT_EVENT_USD = 0.0025;
const DEFAULT_MEMORY_MB = 512;
const MIN_MEMORY_MB = 512;
const PREVIEW_CHARS = 40;
const SHORT_LENGTH = 200;
const LONG_LENGTH = 1000;

export const RAW_COLUMNS = [
  "url", "description", "md5", "xrefs", "length", "rna_type", "sequence",
  "is_active", "publications", "rnacentral_id", "distinct_databases",
  "count_distinct_organisms", "source", "scraped_at",
];
export const DERIVED_COLUMNS = [
  "sequence_length", "length_matches_sequence", "has_sequence", "sequence_preview",
  "gc_percent", "md5_valid", "rnacentral_id_valid", "has_xrefs",
  "has_publications", "length_bucket", "query_in_description",
  "records_returned", "unique_ids", "active_records", "total_bases",
  "average_length", "max_length", "rna_type_count", "longest_id",
];
export const CSV_COLUMNS = [...RAW_COLUMNS, ...DERIVED_COLUMNS];

const MD5_RE = /^[0-9a-f]{32}$/;
const ID_RE = /^URS[0-9A-F]{10}$/;
const INT_RE = /^-?\d+$/;

export function cleanQuery(value) {
  const text = String(value ?? "").trim().split(/\s+/).filter(Boolean).join(" ");
  if (!text) throw new Error("query must not be empty");
  if (text.length > 200) throw new Error("query must be 200 characters or fewer");
  return text;
}

export function buildInput({ query = DEFAULT_QUERY, maxResults = DEFAULT_MAX_RESULTS } = {}) {
  const queryClean = cleanQuery(query);
  let maxInt = Math.trunc(Number(maxResults));
  if (!Number.isFinite(maxInt)) maxInt = DEFAULT_MAX_RESULTS;
  return {
    query: queryClean,
    maxResults: Math.max(1, Math.min(MAX_RESULTS_LIMIT, maxInt)),
  };
}

export function estimateCap(actorInput, memoryMb = DEFAULT_MEMORY_MB) {
  const results = Math.max(0, Math.trunc(Number(actorInput.maxResults ?? 0) || 0));
  const startEvents = Math.max(1, Math.ceil(Number(memoryMb) / 1024));
  return Math.round((startEvents * START_EVENT_USD + results * RESULT_EVENT_USD) * 1e6) / 1e6;
}

export function buildRunUrl({ maxChargeUsd = null, timeoutSecs = null, memoryMb = null } = {}) {
  const params = new URLSearchParams();
  if (maxChargeUsd !== null && maxChargeUsd !== undefined) {
    params.set("maxTotalChargeUsd", Number(maxChargeUsd).toFixed(5));
  }
  if (timeoutSecs !== null && timeoutSecs !== undefined) {
    params.set("timeout", String(Math.trunc(timeoutSecs)));
  }
  if (memoryMb !== null && memoryMb !== undefined) {
    params.set("memory", String(Math.trunc(memoryMb)));
  }
  const query = params.toString();
  return `${API_BASE}/acts/${ACTOR_ID}/run-sync-get-dataset-items${query ? `?${query}` : ""}`;
}

export function cleanText(value) {
  return value === null || value === undefined ? "" : String(value).trim();
}

export function toInt(value) {
  if (value === null || value === undefined || typeof value === "boolean") return null;
  if (typeof value === "number") return Number.isInteger(value) ? value : null;
  const text = String(value).trim();
  return INT_RE.test(text) ? Number(text) : null;
}

export function sequencePreview(sequence) {
  if (!sequence) return null;
  if (sequence.length <= PREVIEW_CHARS) return sequence;
  return `${sequence.slice(0, PREVIEW_CHARS)}...`;
}

export function gcPercent(sequence) {
  if (!sequence) return null;
  const upper = sequence.toUpperCase();
  let gc = 0;
  for (const char of upper) {
    if (char === "G" || char === "C") gc += 1;
  }
  return Math.round((gc * 100.0 / upper.length) * 100) / 100;
}

export function lengthBucket(length) {
  if (length === null || length === undefined) return null;
  if (length < SHORT_LENGTH) return "short";
  if (length < LONG_LENGTH) return "medium";
  return "long";
}

export function runStats(rows = []) {
  const ids = new Set();
  let active = 0;
  const lengths = [];
  const rnaTypes = new Set();
  let longestId = null;
  let longestLength = null;
  for (const row of rows) {
    const id = cleanText(row?.rnacentral_id);
    if (id) ids.add(id);
    if (row?.is_active === true) active += 1;
    const length = toInt(row?.length);
    if (length !== null) lengths.push(length);
    const rnaType = cleanText(row?.rna_type);
    if (rnaType) rnaTypes.add(rnaType);
    if (length !== null && (longestLength === null || length > longestLength)) {
      longestLength = length;
      longestId = id || null;
    }
  }
  const total = lengths.reduce((sum, value) => sum + value, 0);
  return {
    records_returned: rows.length,
    unique_ids: ids.size,
    active_records: active,
    total_bases: total,
    average_length: lengths.length ? Math.round((total / lengths.length) * 10) / 10 : null,
    max_length: lengths.length ? Math.max(...lengths) : null,
    rna_type_count: rnaTypes.size,
    longest_id: longestId,
  };
}

export function normalizeRow(row, query = "", stats = null) {
  const rawSequence = row?.sequence;
  const sequence = typeof rawSequence === "string" ? rawSequence.trim() || null : null;
  const sequenceLength = sequence !== null ? sequence.length : null;
  const parsedLength = toInt(row?.length);
  const md5 = cleanText(row?.md5).toLowerCase();
  const rnacentralId = cleanText(row?.rnacentral_id);
  const description = cleanText(row?.description);
  const queryNorm = String(query ?? "").trim().split(/\s+/).filter(Boolean).join(" ").toLowerCase();
  return {
    ...row,
    sequence_length: sequenceLength,
    length_matches_sequence:
      parsedLength !== null && sequenceLength !== null ? parsedLength === sequenceLength : null,
    has_sequence: sequenceLength !== null,
    sequence_preview: sequencePreview(sequence),
    gc_percent: gcPercent(sequence),
    md5_valid: MD5_RE.test(md5),
    rnacentral_id_valid: ID_RE.test(rnacentralId),
    has_xrefs: Boolean(cleanText(row?.xrefs)),
    has_publications: Boolean(cleanText(row?.publications)),
    length_bucket: lengthBucket(parsedLength),
    query_in_description: Boolean(queryNorm && description && description.toLowerCase().includes(queryNorm)),
    ...(stats ?? runStats([row])),
  };
}

export function normalizeRows(rows = [], query = "") {
  const real = rows.filter((row) => row && typeof row === "object" && !Array.isArray(row));
  const stats = runStats(real);
  return real.map((row) => normalizeRow(row, query, stats));
}

export function flattenRow(row) {
  const flat = {};
  for (const column of CSV_COLUMNS) flat[column] = row?.[column] ?? null;
  return flat;
}

function csvCell(value) {
  if (value === null || value === undefined) return "";
  const text = String(value);
  return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

export function toCsv(rows) {
  const lines = [CSV_COLUMNS.join(",")];
  for (const row of rows) {
    const flat = flattenRow(row);
    lines.push(CSV_COLUMNS.map((column) => csvCell(flat[column])).join(","));
  }
  return `${lines.join("\n")}\n`;
}

export async function fetchRows(actorInput, token, { maxChargeUsd = null, timeoutSecs = null, memoryMb = null } = {}) {
  const url = buildRunUrl({ maxChargeUsd, timeoutSecs, memoryMb });
  const response = await fetch(url, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      "User-Agent": "starter-rnacentral-sequences-scraper/1.0",
    },
    body: JSON.stringify(actorInput),
  });
  if (!response.ok) {
    const detail = (await response.text()).slice(0, 500);
    throw new Error(`Apify API returned HTTP ${response.status}: ${detail}`);
  }
  const payload = await response.json();
  if (!Array.isArray(payload)) {
    throw new Error(`Unexpected response from the Apify API: ${JSON.stringify(payload).slice(0, 500)}`);
  }
  return payload;
}

export function summarize(rows) {
  if (rows.length === 0) return "0 RNAcentral records returned";
  const stats = runStats(rows);
  const average = stats.average_length !== null ? stats.average_length : "unknown";
  return `${rows.length} RNAcentral record(s): ${stats.active_records} active, ${stats.unique_ids} unique ID(s), ${stats.rna_type_count} RNA type(s), ${stats.total_bases} nt total, average length ${average}`;
}

function parseArgs(argv) {
  const args = {
    query: DEFAULT_QUERY, maxResults: DEFAULT_MAX_RESULTS,
    maxCharge: null, timeout: null, memory: DEFAULT_MEMORY_MB, token: null,
    output: null, csv: null, dryRun: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const flag = argv[i];
    const next = () => {
      if (i + 1 >= argv.length) throw new Error(`Missing value for ${flag}`);
      i += 1;
      return argv[i];
    };
    switch (flag) {
      case "--query": args.query = next(); break;
      case "--max-results": args.maxResults = Number(next()); break;
      case "--max-charge": args.maxCharge = Number(next()); break;
      case "--timeout": args.timeout = Number(next()); break;
      case "--memory": args.memory = Number(next()); break;
      case "--token": args.token = next(); break;
      case "--output": args.output = next(); break;
      case "--csv": args.csv = next(); break;
      case "--dry-run": args.dryRun = true; break;
      case "--help":
      case "-h": args.help = true; break;
      default: throw new Error(`Unknown option: ${flag}`);
    }
  }
  return args;
}

const HELP = `Fetch RNAcentral sequence records with the RNAcentral Sequences Scraper Apify Actor.

Options:
  --query <text>            Search text sent as query (default human)
  --max-results <n>         Maximum records, 1-100 (default 10)
  --max-charge <usd>        Apify maxTotalChargeUsd cap; defaults to the computed worst case
  --timeout <secs>          Apify run timeout
  --memory <mb>             Apify memory in MB (minimum 512, default 512)
  --token <token>           Apify token (default APIFY_TOKEN environment variable)
  --output <file>           Write full JSON rows to a file
  --csv <file>              Write a flat CSV to a file
  --dry-run                 Print the request without calling Apify

Actor page: ${PRODUCT_URL}
`;

export async function main(argv = process.argv.slice(2)) {
  let args;
  try {
    args = parseArgs(argv);
  } catch (error) {
    console.error(`Input error: ${error.message}`);
    return 2;
  }
  if (args.help) {
    console.log(HELP);
    return 0;
  }
  if (!Number.isFinite(args.memory) || args.memory < MIN_MEMORY_MB) {
    console.error(`Input error: --memory must be at least ${MIN_MEMORY_MB}`);
    return 2;
  }
  if (args.timeout !== null && (!Number.isFinite(args.timeout) || args.timeout <= 0)) {
    console.error("Input error: --timeout must be greater than 0");
    return 2;
  }
  let payload;
  try {
    payload = buildInput({ query: args.query, maxResults: args.maxResults });
  } catch (error) {
    console.error(`Input error: ${error.message}`);
    return 2;
  }
  const computedCap = estimateCap(payload, args.memory);
  const cap = args.maxCharge !== null ? args.maxCharge : computedCap;
  if (!Number.isFinite(cap) || cap <= 0) {
    console.error("Input error: --max-charge must be greater than 0");
    return 2;
  }
  const url = buildRunUrl({ maxChargeUsd: cap, timeoutSecs: args.timeout, memoryMb: args.memory });
  if (args.dryRun) {
    console.log(JSON.stringify({
      url, input: payload,
      max_total_charge_usd: cap, estimated_max_charge_usd: computedCap,
    }, null, 2));
    return 0;
  }
  const token = args.token ?? process.env.APIFY_TOKEN ?? "";
  if (!token) {
    console.error(`Missing APIFY_TOKEN. Get a free token at ${TOKEN_URL} and export APIFY_TOKEN.`);
    return 2;
  }
  let rows;
  try {
    rows = await fetchRows(payload, token, {
      maxChargeUsd: cap, timeoutSecs: args.timeout, memoryMb: args.memory,
    });
  } catch (error) {
    console.error(error.message);
    return 1;
  }
  const normalized = normalizeRows(rows, payload.query);
  if (args.output) {
    await writeFile(args.output, `${JSON.stringify(normalized, null, 2)}\n`, "utf8");
  }
  if (args.csv) {
    await writeFile(args.csv, toCsv(normalized), "utf8");
  }
  if (args.output || args.csv) {
    console.error(summarize(normalized));
    if (args.output) console.error(`JSON: ${args.output}`);
    if (args.csv) console.error(`CSV: ${args.csv}`);
  } else {
    console.log(JSON.stringify(normalized, null, 2));
  }
  return 0;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main().then((code) => process.exit(code));
}
