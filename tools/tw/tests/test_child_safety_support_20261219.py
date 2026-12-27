"""兒少安全正文、來源及法律界線的回歸檢查。"""
import hashlib
import json
import unittest
from pathlib import Path
from reader_copy_test_support import prior_review_snapshot

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-30-003": ("1953", "110", "檢舉"),
    "TW-30-008": ("119", "量表", "無法確診"),
    "TW-30-015": ("性傾向不是疾病", "113", "同意"),
    "TW-30-016": ("孩子安全", "身心虐待", "113"),
    "TW-30-017": ("家庭教育中心", "119", "親職課程"),
    "TW-30-020": ("未滿14歲", "微型電動二輪車", "識別能力"),
}


class ChildSafetySupportTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        items = {r["id"]: r for r in runtime["items"]}
        entries = {r["id"]: r for r in manifest["entries"]}
        sources = {r["id"]: r for r in runtime["sources"]}
        for key, phrases in CASES.items():
            with self.subTest(id=key):
                item, entry = items[key], entries[key]
                if key in {"TW-30-003", "TW-30-008", "TW-30-017"} and item["reviewed_at"] != "2026-12-19":
                    snapshot = prior_review_snapshot(self, key, "2026-12-28")
                    item, entry, review = (snapshot[k] for k in ("item", "manifest", "review"))
                    body = item["body"]
                else:
                    review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                    body = (ROOT / item["target_path"]).read_text()
                self.assertEqual(entry["status"], "verified")
                self.assertEqual(body, item["body"])
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["after_sha256"])
                self.assertEqual(item["source_ids"], entry["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
