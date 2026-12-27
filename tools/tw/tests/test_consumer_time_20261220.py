"""通勤、拖延、訂閱與消費指引的正文和來源契約。"""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-04-013": ("150人", "心理師", "1925"),
    "TW-04-018": ("每週省5小時", "押金", "雨天"),
    "TW-05-001": ("信用卡", "取消成功", "扣款"),
    "TW-05-004": ("補貼款", "申訴", "攜碼"),
    "TW-05-021": ("三日以上", "退費", "教練"),
    "TW-05-023": ("七日", "合理例外", "書面通知"),
    "TW-05-024": ("單件價格", "檢驗標識", "運費"),
}


class ConsumerTimeTests(unittest.TestCase):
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
