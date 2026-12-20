"""專注與辦事正文、來源及審閱契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-03-001": ("緊急", "出勤"),
    "TW-03-005": ("交班", "加班"),
    "TW-03-006": ("中斷", "緊急"),
    "TW-03-007": ("安全", "核對"),
    "TW-03-010": ("期限", "安全"),
    "TW-03-012": ("防音", "警報"),
    "TW-03-019": ("30日", "陳情", "調解"),
}


class FocusDecisionsTests(unittest.TestCase):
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
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["after_sha256"])
                self.assertEqual(item["source_ids"], entries[key]["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for source_id in item["source_ids"]:
                    self.assertIn(sources[source_id]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
