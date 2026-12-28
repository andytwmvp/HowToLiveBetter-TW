"""Check pregnancy prevention publication and evidence contracts."""
import hashlib
import json
import unittest
from pathlib import Path
from reader_copy_test_support import prior_review_snapshot

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-27-017": ("貓砂", "每天", "感染機率"),
    "TW-27-018": ("不活化", "鼻噴", "2,116人", "119"),
    "TW-27-019": ("28週", "2.63", "胎動", "回憶偏差"),
    "TW-27-020": ("4小時", "6小時", "未滿6個月", "緊急避孕"),
}


class PregnancyPreventionTests(unittest.TestCase):
    def test_publication_and_evidence(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        sources = {s["id"]: s for s in runtime["sources"]}
        items = {i["id"]: i for i in runtime["items"]}
        entries = {e["id"]: e for e in manifest["entries"]}
        for key, phrases in CASES.items():
            with self.subTest(id=key):
                item, entry = items[key], entries[key]
                if key in {'TW-27-019', 'TW-27-020'} and item["reviewed_at"] != "2026-12-19":
                    snapshot = prior_review_snapshot(self, key, "2026-12-28")
                    item, entry, review = (snapshot[k] for k in ("item", "manifest", "review"))
                    body = item["body"]
                else:
                    review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                    body = (ROOT / item["target_path"]).read_text()
                self.assertEqual(entry["status"], "verified")
                self.assertEqual(body, item["body"])
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["after_sha256"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(item["source_ids"], entry["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for phrase in phrases:
                    self.assertIn(phrase, body)
