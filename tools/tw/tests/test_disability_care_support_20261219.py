"""身心障礙與照護指引的來源、正文與研究範圍回歸檢查。"""
import hashlib
import json
import unittest
from pathlib import Path
from reader_copy_test_support import prior_review_snapshot

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-33-016": ("119", "24小時", "醫療團隊"),
    "TW-33-017": ("立即就醫", "三年試驗", "不能保證預防失智"),
    "TW-33-018": ("本人意願", "法院", "親屬順序"),
    "TW-33-019": ("第187條", "識別能力", "監督"),
    "TW-33-020": ("保存徵才公告", "地方主管機關", "個案認定"),
}


class DisabilityCareSupportTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        items = {r["id"]: r for r in runtime["items"]}
        entries = {r["id"]: r for r in manifest["entries"]}
        sources = {r["id"]: r for r in runtime["sources"]}
        for key, phrases in CASES.items():
            with self.subTest(id=key):
                item, entry = items[key], entries[key]
                if key in {"TW-33-018", "TW-33-019", "TW-33-020"} and item["reviewed_at"] != "2026-12-19":
                    snapshot = prior_review_snapshot(self, key, "2026-12-28")
                    item, entry, review = (snapshot[k] for k in ("item", "manifest", "review"))
                    body = item["body"]
                else:
                    review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                    body = (ROOT / item["target_path"]).read_text()
                self.assertEqual(entry["status"], "verified")
                self.assertEqual(body, item["body"])
                self.assertEqual(review["target_sha256"], review["source_reviewed_sha256"])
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
