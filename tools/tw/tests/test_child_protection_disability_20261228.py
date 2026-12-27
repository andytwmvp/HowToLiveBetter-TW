"""核對兒少保護、網路使用及身心障礙權益再審的證據與行動。"""
import hashlib
import json
import unittest
from pathlib import Path

from reader_copy_test_support import historical_review_snapshot

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-30-017": ("110", "119", "113", "不得對兒少身心虐待", "親職課程"),
    "TW-30-018": ("110", "119", "113", "無法診斷", "個別機構是否合法"),
    "TW-33-019": ("第187條", "識別能力", "監督", "第四項", "輔助宣告"),
    "TW-33-020": ("保存徵才公告", "第5條", "地方主管機關", "個案認定"),
}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class ChildProtectionDisabilityTests(unittest.TestCase):
    def test_reader_evidence_and_history(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {r["id"]: r for r in runtime["items"]}
        sources = {r["id"]: r for r in runtime["sources"]}
        manifest = {r["id"]: r for r in read("localization/manifest.json")["entries"]}
        records = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in CASES:
            with self.subTest(id=key):
                row = next(r for r in reversed(records) if r["id"] == key and r["reviewed_at"] == "2026-12-28")
                item = items[key]
                if item["reviewed_at"] != row["reviewed_at"]:
                    snapshot = historical_review_snapshot(self, key, row["reviewed_at"], row)
                    item, review, entry = (snapshot[k] for k in ("item", "review", "manifest"))
                else:
                    review = read(f"localization/reviews/{key}.json")
                    entry = manifest[key]
                    self.assertEqual((ROOT / item["target_path"]).read_text(), item["body"])
                digest = hashlib.sha256(item["body"].encode()).hexdigest()
                self.assertEqual(digest, row["after_sha256"])
                self.assertEqual(digest, review["source_reviewed_sha256"])
                self.assertEqual(hashlib.sha256(row["previous_body"].encode()).hexdigest(), row["before_sha256"])
                self.assertEqual(item["source_ids"], entry["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertEqual(row["source_checks"], review["source_checks"])
                self.assertFalse(review["professional_review"]["obtained"])
                bundle = ROOT / row["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), row["source_bundle_sha256"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], item["body"])
                self.assertTrue(row["legal_temporal_checks"])

    def test_reader_actions(self):
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key, phrases in CASES.items():
            row = next(r for r in reversed(rows) if r["id"] == key and r["reviewed_at"] == "2026-12-28")
            for phrase in phrases:
                with self.subTest(id=key, phrase=phrase):
                    self.assertIn(phrase, row["body"])
