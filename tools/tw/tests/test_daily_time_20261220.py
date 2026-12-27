"""家務、新聞與數位工具文章的來源、正文及固定識別碼契約。"""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "014": ("固定月薪", "書面", "長期費用"),
    "015": ("螢幕使用時間", "上限", "幸福感"),
    "016": ("災防告警", "值班", "安全行動"),
    "017": ("快捷鍵", "副本", "巨集"),
}


class DailyTimeTests(unittest.TestCase):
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
