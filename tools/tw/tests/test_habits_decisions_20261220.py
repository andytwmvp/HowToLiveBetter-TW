"""拖延、環境與習慣文章的來源、正文及固定識別碼契約。"""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "009": ("不舒服", "身心科", "多種原因"),
    "010": ("必要聯絡", "共用空間", "通訊"),
    "011": ("退還條件", "緊急預備金", "接受度"),
    "012": ("66天", "39人", "追蹤期間"),
}


class HabitsDecisionsTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        items = {x["id"]: x for x in runtime["items"]}
        entries = {x["id"]: x for x in manifest["entries"]}
        sources = {x["id"]: x for x in runtime["sources"]}
        catalog = (ROOT / "locales/zh-TW/book/ch04/README.md").read_text()
        for suffix, phrases in CASES.items():
            key = "TW-04-" + suffix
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
                self.assertEqual(catalog.count(key + ".md"), 1)
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
