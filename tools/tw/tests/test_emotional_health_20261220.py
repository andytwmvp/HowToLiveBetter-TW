"""情緒健康正文、來源及審閱契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-03-017": ("安全", "暫停"),
    "TW-03-018": ("119", "1925", "身心科"),
    "TW-03-022": ("要求", "心理師"),
    "TW-03-023": ("呼吸", "運動"),
    "TW-03-024": ("書寫", "心理專業"),
}


class EmotionalHealthTests(unittest.TestCase):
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
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["target_sha256"])
                self.assertEqual(item["source_ids"], entries[key]["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for source_id in item["source_ids"]:
                    self.assertIn(sources[source_id]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)

    def test_research_limitations_recorded(self):
        for key in ("TW-03-023", "TW-03-024"):
            with self.subTest(id=key):
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                for field in ("period", "population", "numerator", "denominator", "event_definition", "limitations"):
                    self.assertTrue(review["statistics_assessed"][0][field])
