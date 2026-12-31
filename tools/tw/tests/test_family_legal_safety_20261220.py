"""平台、個資及授權文章的正文與來源契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "011": ("贈與", "借款", "登記", "匯款"),
    "012": ("第1023條", "家庭生活費用", "保證人"),
    "013": ("書約", "證人", "戶口名簿", "50元", "同性"),
    "018": ("同性", "繼承", "意定監護", "醫療"),
    "021": ("登記", "繼承", "境外婚姻", "特留分"),
    "022": ("第1020條之1", "第1020條之2", "六個月", "110", "113"),
}


class FamilyLegalSafetyTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        entries = {entry["id"]: entry for entry in manifest["entries"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        for suffix, phrases in CASES.items():
            key = "TW-10-" + suffix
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
