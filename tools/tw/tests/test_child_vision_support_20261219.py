"""兒童視力指引的來源、正文與研究範圍回歸檢查。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-30-004": ("120分鐘", "16校693名", "0.35屈光度", "唯一有效門檻"),
    "TW-30-005": ("2歲以下", "1小時", "條文沒有訂"),
    "TW-30-006": ("立即", "視網膜", "不代表一定"),
    "TW-30-007": ("篩檢", "無法單憑", "附表"),
    "TW-30-009": ("治癒近視", "副作用", "眼底風險"),
    "TW-30-012": ("是否需要散瞳驗光", "畏光", "立即就醫"),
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
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["source_reviewed_sha256"])
                self.assertEqual(item["source_ids"], entry["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
        trial = json.loads((ROOT / "localization/reviews/TW-30-004.json").read_text())["statistics_assessed"][0]
        self.assertEqual(trial["source_id"], "vision_taiwan_trial")
        self.assertIn("693", trial["population"])
        self.assertIn("非全國", trial["denominator"])
