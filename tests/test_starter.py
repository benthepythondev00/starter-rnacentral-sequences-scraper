import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import fetch_rnacentral  # noqa: E402

DERIVED = (
    "sequence_length",
    "length_matches_sequence",
    "has_sequence",
    "sequence_preview",
    "gc_percent",
    "md5_valid",
    "rnacentral_id_valid",
    "has_xrefs",
    "has_publications",
    "length_bucket",
    "query_in_description",
    "records_returned",
    "unique_ids",
    "active_records",
    "total_bases",
    "average_length",
    "max_length",
    "rna_type_count",
    "longest_id",
)
SAMPLE_ROWS = json.loads((ROOT / "examples" / "sample-output.json").read_text(encoding="utf-8"))
RAW_ROWS = [{key: value for key, value in row.items() if key not in DERIVED} for row in SAMPLE_ROWS]


class RNAcentralStarterTests(unittest.TestCase):
    def test_build_input_defaults_and_clamps(self) -> None:
        payload = fetch_rnacentral.build_input()
        self.assertEqual(payload, {"query": "human", "maxResults": 10})

        payload = fetch_rnacentral.build_input(query="  Homo   sapiens ", max_results=5000)
        self.assertEqual(payload, {"query": "Homo sapiens", "maxResults": 100})

        payload = fetch_rnacentral.build_input(max_results=0)
        self.assertEqual(payload["maxResults"], 1)

        payload = fetch_rnacentral.build_input(max_results=3)
        self.assertEqual(payload["maxResults"], 3)

    def test_build_input_validates_query(self) -> None:
        with self.assertRaises(ValueError):
            fetch_rnacentral.build_input(query="")
        with self.assertRaises(ValueError):
            fetch_rnacentral.build_input(query="   ")
        with self.assertRaises(ValueError):
            fetch_rnacentral.build_input(query=None)
        with self.assertRaises(ValueError):
            fetch_rnacentral.build_input(query="a" * 201)
        self.assertEqual(fetch_rnacentral.build_input(query="a" * 200)["query"], "a" * 200)

    def test_estimate_cap_and_run_url(self) -> None:
        ten = fetch_rnacentral.build_input(max_results=10)
        self.assertAlmostEqual(fetch_rnacentral.estimate_cap(ten), 0.02505, places=6)
        three = fetch_rnacentral.build_input(max_results=3)
        self.assertAlmostEqual(fetch_rnacentral.estimate_cap(three), 0.00755, places=6)
        self.assertAlmostEqual(
            fetch_rnacentral.estimate_cap(three, memory_mb=2048), 0.0076, places=6
        )
        hundred = fetch_rnacentral.build_input(max_results=100)
        self.assertAlmostEqual(fetch_rnacentral.estimate_cap(hundred), 0.25005, places=6)
        url = fetch_rnacentral.build_run_url(max_charge_usd=0.00755, memory_mb=512)
        self.assertIn(
            "/acts/benthepythondev~rnacentral-sequences-scraper/run-sync-get-dataset-items?", url
        )
        self.assertIn("maxTotalChargeUsd=0.00755", url)
        self.assertIn("memory=512", url)
        self.assertNotIn("timeout=", url)
        url = fetch_rnacentral.build_run_url(max_charge_usd=0.02505, timeout_secs=120, memory_mb=1024)
        self.assertIn("maxTotalChargeUsd=0.02505", url)
        self.assertIn("timeout=120", url)
        self.assertIn("memory=1024", url)

    def test_gc_percent_and_sequence_preview(self) -> None:
        self.assertEqual(fetch_rnacentral.gc_percent("GGGGCCCCAA"), 80.0)
        self.assertEqual(fetch_rnacentral.gc_percent("AAAA"), 0.0)
        self.assertEqual(fetch_rnacentral.gc_percent("AUUGC"), 40.0)
        self.assertIsNone(fetch_rnacentral.gc_percent(None))
        self.assertIsNone(fetch_rnacentral.gc_percent(""))
        self.assertEqual(fetch_rnacentral.sequence_preview("A" * 40), "A" * 40)
        self.assertEqual(fetch_rnacentral.sequence_preview("A" * 41), "A" * 40 + "...")
        self.assertIsNone(fetch_rnacentral.sequence_preview(None))
        self.assertEqual(fetch_rnacentral.length_bucket(0), "short")
        self.assertEqual(fetch_rnacentral.length_bucket(199), "short")
        self.assertEqual(fetch_rnacentral.length_bucket(200), "medium")
        self.assertEqual(fetch_rnacentral.length_bucket(999), "medium")
        self.assertEqual(fetch_rnacentral.length_bucket(1000), "long")
        self.assertIsNone(fetch_rnacentral.length_bucket(None))

    def test_normalize_rows_adds_derived_fields(self) -> None:
        rows = fetch_rnacentral.normalize_rows(RAW_ROWS, "human")
        self.assertEqual(rows, SAMPLE_ROWS)
        first = rows[0]
        self.assertEqual(first["rnacentral_id"], "URS0004123D1C")
        self.assertEqual(first["sequence_length"], 2911)
        self.assertTrue(first["length_matches_sequence"])
        self.assertTrue(first["has_sequence"])
        self.assertEqual(first["gc_percent"], 47.54)
        self.assertTrue(first["md5_valid"])
        self.assertTrue(first["rnacentral_id_valid"])
        self.assertTrue(first["has_xrefs"])
        self.assertTrue(first["has_publications"])
        self.assertEqual(first["length_bucket"], "long")
        self.assertTrue(first["query_in_description"])
        self.assertFalse(rows[1]["query_in_description"])
        self.assertEqual(first["records_returned"], 3)
        self.assertEqual(first["unique_ids"], 3)
        self.assertEqual(first["active_records"], 3)
        self.assertEqual(first["total_bases"], 6176)
        self.assertEqual(first["average_length"], 2058.7)
        self.assertEqual(first["max_length"], 2919)
        self.assertEqual(first["rna_type_count"], 2)
        self.assertEqual(first["longest_id"], "URS0004123D1B")

    def test_derived_fields_handle_missing_and_string_values(self) -> None:
        rows = fetch_rnacentral.normalize_rows([
            {
                "url": "https://rnacentral.org/api/v1/rna/URS0000000001",
                "description": "Homo sapiens transfer RNA",
                "md5": "a" * 32,
                "xrefs": "",
                "length": "77",
                "rna_type": "tRNA",
                "sequence": "GGGGCCCCAA",
                "is_active": True,
                "publications": None,
                "rnacentral_id": "URS0000000001",
                "distinct_databases": None,
                "count_distinct_organisms": 2,
                "source": "RNAcentral",
                "scraped_at": "2026-12-16T00:00:00+00:00",
            },
            {
                "url": "https://rnacentral.org/api/v1/rna/BAD-ID",
                "description": None,
                "md5": "not-a-hash",
                "xrefs": "https://rnacentral.org/api/v1/rna/BAD-ID/xrefs",
                "length": 1500,
                "rna_type": "",
                "sequence": None,
                "is_active": False,
                "publications": "https://rnacentral.org/api/v1/rna/BAD-ID/publications",
                "rnacentral_id": "BAD-ID",
                "distinct_databases": "RNAcentral",
                "count_distinct_organisms": 1,
                "source": "RNAcentral",
                "scraped_at": "2026-12-16T00:00:00+00:00",
            },
        ], "HOMO SAPIENS")
        self.assertEqual(rows[0]["sequence_length"], 10)
        self.assertFalse(rows[0]["length_matches_sequence"])
        self.assertTrue(rows[0]["has_sequence"])
        self.assertEqual(rows[0]["gc_percent"], 80.0)
        self.assertTrue(rows[0]["md5_valid"])
        self.assertTrue(rows[0]["rnacentral_id_valid"])
        self.assertFalse(rows[0]["has_xrefs"])
        self.assertFalse(rows[0]["has_publications"])
        self.assertEqual(rows[0]["length_bucket"], "short")
        self.assertTrue(rows[0]["query_in_description"])
        self.assertIsNone(rows[1]["sequence_length"])
        self.assertIsNone(rows[1]["length_matches_sequence"])
        self.assertFalse(rows[1]["has_sequence"])
        self.assertIsNone(rows[1]["sequence_preview"])
        self.assertIsNone(rows[1]["gc_percent"])
        self.assertFalse(rows[1]["md5_valid"])
        self.assertFalse(rows[1]["rnacentral_id_valid"])
        self.assertTrue(rows[1]["has_xrefs"])
        self.assertTrue(rows[1]["has_publications"])
        self.assertEqual(rows[1]["length_bucket"], "long")
        self.assertFalse(rows[1]["query_in_description"])
        self.assertEqual(rows[0]["records_returned"], 2)
        self.assertEqual(rows[0]["unique_ids"], 2)
        self.assertEqual(rows[0]["active_records"], 1)
        self.assertEqual(rows[0]["total_bases"], 1577)
        self.assertEqual(rows[0]["average_length"], 788.5)
        self.assertEqual(rows[0]["max_length"], 1500)
        self.assertEqual(rows[0]["rna_type_count"], 1)
        self.assertEqual(rows[0]["longest_id"], "BAD-ID")

    def test_empty_and_summary_output(self) -> None:
        self.assertEqual(fetch_rnacentral.normalize_rows([]), [])
        self.assertEqual(fetch_rnacentral.summarize([]), "0 RNAcentral records returned")
        self.assertEqual(
            fetch_rnacentral.summarize(SAMPLE_ROWS),
            "3 RNAcentral record(s): 3 active, 3 unique ID(s), 2 RNA type(s), 6176 nt total, average length 2058.7",
        )
        self.assertEqual(fetch_rnacentral.normalize_rows([None, "bad", 3]), [])

    def test_csv_output_keeps_all_columns(self) -> None:
        rows = fetch_rnacentral.normalize_rows(RAW_ROWS, "human")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sequences.csv"
            fetch_rnacentral.write_csv(rows, str(path))
            with path.open(encoding="utf-8") as handle:
                out = list(csv.DictReader(handle))
        self.assertEqual(len(out), 3)
        self.assertEqual(list(out[0].keys()), fetch_rnacentral.CSV_COLUMNS)
        self.assertEqual(out[0]["rnacentral_id"], "URS0004123D1C")
        self.assertEqual(out[0]["rna_type"], "rRNA")
        self.assertEqual(out[0]["gc_percent"], "47.54")
        self.assertEqual(out[0]["length_matches_sequence"], "True")
        self.assertEqual(out[0]["has_sequence"], "True")
        self.assertEqual(out[0]["total_bases"], "6176")
        self.assertEqual(out[0]["average_length"], "2058.7")
        self.assertEqual(out[0]["longest_id"], "URS0004123D1B")

    def test_python_cli_dry_run(self) -> None:
        result = subprocess.run(
            [sys.executable, "python/fetch_rnacentral.py", "--max-results", "3", "--dry-run"],
            cwd=ROOT, text=True, capture_output=True, check=True,
        )
        payload = json.loads(result.stdout)
        self.assertEqual(payload["input"], {"query": "human", "maxResults": 3})
        self.assertAlmostEqual(payload["max_total_charge_usd"], 0.00755, places=6)
        self.assertAlmostEqual(payload["estimated_max_charge_usd"], 0.00755, places=6)
        self.assertIn("memory=512", payload["url"])

    def test_node_cli_dry_run(self) -> None:
        result = subprocess.run(
            ["node", "node/fetch_rnacentral.mjs", "--max-results", "3", "--dry-run"],
            cwd=ROOT, text=True, capture_output=True, check=True,
        )
        payload = json.loads(result.stdout)
        self.assertEqual(payload["input"], {"query": "human", "maxResults": 3})
        self.assertAlmostEqual(payload["max_total_charge_usd"], 0.00755, places=6)
        self.assertAlmostEqual(payload["estimated_max_charge_usd"], 0.00755, places=6)
        self.assertIn("memory=512", payload["url"])

    def test_python_and_node_dry_run_agree(self) -> None:
        args = ["--query", "Homo sapiens", "--max-results", "25", "--dry-run"]
        py = subprocess.run(
            [sys.executable, "python/fetch_rnacentral.py", *args],
            cwd=ROOT, text=True, capture_output=True, check=True,
        )
        node = subprocess.run(
            ["node", "node/fetch_rnacentral.mjs", *args],
            cwd=ROOT, text=True, capture_output=True, check=True,
        )
        self.assertEqual(json.loads(py.stdout), json.loads(node.stdout))
        self.assertAlmostEqual(json.loads(py.stdout)["max_total_charge_usd"], 0.06255, places=6)
        self.assertEqual(json.loads(py.stdout)["input"]["query"], "Homo sapiens")

        high = subprocess.run(
            [sys.executable, "python/fetch_rnacentral.py", "--max-results", "500", "--dry-run"],
            cwd=ROOT, text=True, capture_output=True, check=True,
        )
        payload = json.loads(high.stdout)
        self.assertEqual(payload["input"]["maxResults"], 100)
        self.assertAlmostEqual(payload["max_total_charge_usd"], 0.25005, places=6)

    def test_cli_rejects_invalid_inputs(self) -> None:
        py = [sys.executable, "python/fetch_rnacentral.py"]
        low_memory = subprocess.run(py + ["--memory", "256", "--dry-run"], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(low_memory.returncode, 2)
        self.assertIn("--memory must be at least 512", low_memory.stderr)
        empty_query = subprocess.run(py + ["--query", "", "--dry-run"], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(empty_query.returncode, 2)
        self.assertIn("query must not be empty", empty_query.stderr)
        zero_charge = subprocess.run(py + ["--max-charge", "0", "--dry-run"], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(zero_charge.returncode, 2)
        self.assertIn("--max-charge must be greater than 0", zero_charge.stderr)
        zero_timeout = subprocess.run(py + ["--timeout", "0", "--dry-run"], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(zero_timeout.returncode, 2)
        self.assertIn("--timeout must be greater than 0", zero_timeout.stderr)

        node = ["node", "node/fetch_rnacentral.mjs"]
        node_memory = subprocess.run(node + ["--memory", "256", "--dry-run"], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(node_memory.returncode, 2)
        node_query = subprocess.run(node + ["--query", "", "--dry-run"], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(node_query.returncode, 2)
        self.assertIn("query must not be empty", node_query.stderr)
        node_charge = subprocess.run(node + ["--max-charge", "0", "--dry-run"], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(node_charge.returncode, 2)
        node_timeout = subprocess.run(node + ["--timeout", "0", "--dry-run"], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(node_timeout.returncode, 2)

    def test_sample_output_and_snapshot_contract(self) -> None:
        sample_input = json.loads((ROOT / "examples/sample-input.json").read_text(encoding="utf-8"))
        self.assertEqual(sample_input, {"query": "human", "maxResults": 3})
        self.assertEqual(len(SAMPLE_ROWS), 3)
        self.assertEqual(fetch_rnacentral.normalize_rows(RAW_ROWS, "human"), SAMPLE_ROWS)
        snapshot = json.loads((ROOT / "schema/actor-snapshot.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["actor"]["id"], "n43aczjQRwyJevAl1")
        self.assertEqual(snapshot["actor"]["fullName"], "benthepythondev/rnacentral-sequences-scraper")
        self.assertEqual(snapshot["sampleRun"]["runId"], "i6uMg2mLhh1NvnaWr")
        self.assertEqual(snapshot["sampleRun"]["datasetId"], "8Ofr181a3qHIfgrzc")
        self.assertEqual(snapshot["sampleRun"]["buildNumber"], "1.0.1")
        self.assertEqual(snapshot["sampleRun"]["status"], "SUCCEEDED")
        self.assertEqual(snapshot["sampleRun"]["rows"], 3)
        self.assertAlmostEqual(snapshot["pricing"]["apify-default-dataset-item"]["FREE"], 0.0025, places=6)
        self.assertAlmostEqual(snapshot["pricing"]["apify-default-dataset-item"]["GOLD"], 0.002, places=6)
        self.assertAlmostEqual(snapshot["pricing"]["apify-actor-start"]["FREE"], 0.00005, places=6)
        schema = json.loads((ROOT / "schema/input-schema.json").read_text(encoding="utf-8"))
        self.assertEqual(set(schema["properties"]), {"query", "maxResults"})
        self.assertEqual(schema["properties"]["query"]["prefill"], "human")
        self.assertEqual(schema["properties"]["maxResults"]["maximum"], 1000)
        self.assertEqual(schema["properties"]["maxResults"]["prefill"], 3)
        dataset = json.loads((ROOT / "schema/dataset-schema.json").read_text(encoding="utf-8"))
        fields = dataset["views"]["overview"]["transformation"]["fields"]
        for field in ("url", "description", "md5", "xrefs", "length", "rna_type", "sequence", "is_active", "publications", "rnacentral_id", "distinct_databases", "count_distinct_organisms", "source", "scraped_at"):
            self.assertIn(field, fields)
        for row in SAMPLE_ROWS:
            flat = fetch_rnacentral.flatten_row(row)
            for column in fetch_rnacentral.CSV_COLUMNS:
                self.assertIn(column, flat)

    def test_readme_and_skill_contract(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for needle in (
            "https://apify.com/benthepythondev/rnacentral-sequences-scraper",
            "python/fetch_rnacentral.py",
            "node/fetch_rnacentral.mjs",
            "maxTotalChargeUsd",
            "query",
            "gc_percent",
            "Free plan",
            "CC0",
        ):
            self.assertIn(needle, readme)
        skill = (ROOT / "skills/rnacentral-sequences-scraper-starter/SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill.startswith("---\nname: rnacentral-sequences-scraper-starter\n"))
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("RNAcentral Sequences Scraper", llms)
        self.assertIn("rnacentral-sequences-scraper", llms)


if __name__ == "__main__":
    unittest.main()
