"""留學指引的來源、正文與研究範圍回歸檢查。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-32-003": ("20小時", "24小時", "10小時", "48小時"),
    "TW-32-004": ("停止工作", "加拿大", "英國"),
    "TW-32-007": ("抵達澳洲", "豁免", "拒絕入境"),
    "TW-32-008": ("776英鎊", "簽證期間", "另計"),
    "TW-32-011": ("90日", "150日", "累計"),
    "TW-32-012": ("2026年1月1日", "公立學校", "魁北克"),
}


class StudyAbroadSupportTests(unittest.TestCase):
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
