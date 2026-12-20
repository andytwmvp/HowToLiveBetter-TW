"""消費、保育與著作權指引的正文、來源及適用界線。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-09-008": ("165", "第339條", "活動", "驗證碼"),
    "TW-09-014": ("1999", "第85條", "名錄", "森林"),
    "TW-09-023": ("110", "113", "第80條", "第81條"),
    "TW-09-024": ("第65條", "公開傳輸", "盜版", "未收費"),
    "TW-09-025": ("改作", "授權", "合理使用", "名字"),
    "TW-09-027": ("第44、45條", "第48條", "第18條", "公告"),
}


class ConsumerRightsTests(unittest.TestCase):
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
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
