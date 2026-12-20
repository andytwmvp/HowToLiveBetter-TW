"""通勤、拖延、訂閱與消費指引的正文和來源契約。"""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-05-002": ("114年度", "6月1日", "所得"),
    "TW-05-003": ("租金補貼", "社會住宅", "戶籍"),
    "TW-05-009": ("7歲", "法定代理人", "詐術"),
    "TW-05-020": ("6%", "薪資所得", "急用金"),
    "TW-05-025": ("健保", "除外責任", "解約金"),
    "TW-05-040": ("收入", "受益人", "保費"),
}

class HouseholdFinanceTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        items = {x["id"]: x for x in runtime["items"]}
        entries = {x["id"]: x for x in manifest["entries"]}
        sources = {x["id"]: x for x in runtime["sources"]}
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
                catalog = (ROOT / f"locales/zh-TW/book/ch{key[3:5]}/README.md").read_text()
                self.assertEqual(catalog.count(key + ".md"), 1)
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
