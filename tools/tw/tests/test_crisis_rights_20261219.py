"""衝突求援與勞動權益的正文及證據契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-08-010": ("110", "正當防衛", "現在"),
    "TW-08-011": ("撤離", "必要", "119"),
    "TW-08-012": ("欠薪", "調解", "勞動"),
    "TW-08-014": ("119", "110", "1925"),
    "TW-08-015": ("法院", "2026年8月1日", "警消"),
    "TW-08-029": ("海關", "行李", "申報"),
}


class CrisisRightsTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        entries = {entry["id"]: entry for entry in manifest["entries"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        for key, phrases in CASES.items():
            with self.subTest(id=key):
                item = items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                body = (ROOT / item["target_path"]).read_text()
                self.assertEqual(entries[key]["status"], "verified")
                self.assertEqual(body, item["body"])
                self.assertEqual(review["target_sha256"], review["source_reviewed_sha256"])
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["source_reviewed_sha256"])
                self.assertEqual(item["source_ids"], entries[key]["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for source_id in item["source_ids"]:
                    self.assertIn(sources[source_id]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)

    def test_customs_recheck_preserves_declaration_route(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        item = next(i for i in runtime["items"] if i["id"] == "TW-08-029")
        for phrase in ("申報單", "紅線檯", "海關"):
            self.assertIn(phrase, item["body"])
        self.assertIn("customs_declare_20261231", item["source_ids"])
