"""健康資訊正文、來源及審閱契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-06-015": ("165", "110", "占卜"),
    "TW-06-022": ("水晶", "退換貨", "165"),
    "TW-06-023": ("情緒", "預算", "身心科"),
    "TW-06-024": ("貸款", "維修", "家人"),
    "TW-06-025": ("意志力", "研究", "睡眠"),
    "TW-06-032": ("94.4%", "生命表", "預備金"),
}


class DecisionsSavingsTests(unittest.TestCase):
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
