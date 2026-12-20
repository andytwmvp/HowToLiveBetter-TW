"""平台、個資及授權文章的正文與來源契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "002": ("授權", "第358至360條", "人工智慧"),
    "003": ("第10條之一", "第24條之一", "第64條", "第21條"),
    "004": ("第19條", "第20條", "個資", "著作權"),
    "005": ("165", "第30條", "許可", "同意"),
    "013": ("第11條", "著作財產權", "營業秘密"),
    "014": ("GPL", "原始碼", "授權", "網路"),
    "015": ("第5條", "第8條", "第9條", "18歲", "法定代理人"),
}


class PlatformDigitalRightsTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        entries = {entry["id"]: entry for entry in manifest["entries"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        for suffix, phrases in CASES.items():
            key = "TW-11-" + suffix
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
                self.assertEqual(hashlib.sha256((ROOT / review["source_bundle_path"]).read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
