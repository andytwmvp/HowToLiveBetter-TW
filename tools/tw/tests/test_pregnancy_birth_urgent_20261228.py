"""核對孕產照護與合成代謝類固醇再審的證據與行動。"""
import hashlib
import json
import unittest
from pathlib import Path

from reader_copy_test_support import historical_review_snapshot

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-27-010": ("119", "1.74", "2.95", "差額", "個人機率"),
    "TW-27-019": ("28週", "2.63", "851名", "2,257名", "胎動"),
    "TW-27-020": ("4小時", "6小時", "未滿6個月", "緊急避孕", "處方"),
    "TW-28-005": ("119", "合成代謝類固醇", "憂鬱", "開藥醫師"),
}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class PregnancyBirthUrgentTests(unittest.TestCase):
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


    def test_study_limits(self):
        for key, count in (("TW-27-010", 2), ("TW-27-019", 1)):
            review = read(f"localization/reviews/{key}.json")
            self.assertEqual(len(review["statistics_assessed"]), count)
            for stat in review["statistics_assessed"]:
                self.assertIn("分母", stat["limitations"]) if "分母" in stat["limitations"] else self.assertTrue(stat["denominator"])
                self.assertTrue(stat["source_ids"])

    def test_reader_actions(self):
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key, phrases in CASES.items():
            row = next(r for r in reversed(rows) if r["id"] == key and r["reviewed_at"] == "2026-12-28")
            for phrase in phrases:
                with self.subTest(id=key, phrase=phrase):
                    self.assertIn(phrase, row["body"])
