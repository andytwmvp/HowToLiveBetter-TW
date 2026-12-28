"""兒童視力指引的來源、正文與研究範圍回歸檢查。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-30-010": ("不得公開", "定期評量中的紙筆測驗", "作業"),
    "TW-30-011": ("每次一學年", "二次", "強迫入學"),
    "TW-30-013": ("72至144個月", "6個月及12個月", "牙醫"),
    "TW-30-014": ("無法確診", "12個月", "睡眠"),
    "TW-30-015": ("性傾向不是疾病", "113", "119", "隱私"),
    "TW-30-016": ("身心虐待", "110", "113", "家庭教育中心"),
}


class ChildVisionSupportTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        items = {r["id"]: r for r in runtime["items"]}
        entries = {r["id"]: r for r in manifest["entries"]}
        sources = {r["id"]: r for r in runtime["sources"]}
        for key, phrases in CASES.items():
            with self.subTest(id=key):
                item, entry = items[key], entries[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                body = (ROOT / item["target_path"]).read_text()
                self.assertEqual(entry["status"], "verified")
                self.assertEqual(body, item["body"])
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["after_sha256"])
                self.assertEqual(item["source_ids"], entry["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
