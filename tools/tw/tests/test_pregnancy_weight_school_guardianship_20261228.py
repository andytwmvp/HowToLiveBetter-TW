"""核對孕期戒斷、減重藥品、校園霸凌、青少年情緒與成年監護。"""
import hashlib
import json
import unittest
from pathlib import Path

from reader_copy_test_support import historical_review_snapshot

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-27-004": ("戒斷", "119", "產檢醫師"),
    "TW-28-004": ("持續劇烈腹痛", "處方藥", "21件", "沒有使用人數分母"),
    "TW-30-003": ("20個工作日", "30日", "準則", "故意傷害"),
    "TW-30-008": ("119", "1925", "無法確診", "可信任"),
    "TW-33-018": ("第14條", "第15條之1", "無行為能力", "最佳利益"),
}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class PregnancyWeightSchoolGuardianshipTests(unittest.TestCase):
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

    def test_reader_actions_and_limits(self):
        items = {r["id"]: r for r in read("localization/tw-edition/runtime.json")["items"]}
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key, phrases in CASES.items():
            row = next(r for r in reversed(rows) if r["id"] == key and r["reviewed_at"] == "2026-12-28")
            body = row["body"]
            for phrase in phrases:
                with self.subTest(id=key, phrase=phrase):
                    self.assertIn(phrase, body)
        weight = next(r for r in reversed(rows) if r["id"] == "TW-28-004" and r["reviewed_at"] == "2026-12-28")
        stat = weight["statistics_assessed"][0]
        self.assertEqual(stat["value"], 21)
        self.assertEqual(stat["period"], "2023-01-01至2025-12-31")
        self.assertIn("未提供", stat["denominator"])
        for key in ("TW-30-003", "TW-33-018"):
            row = next(r for r in reversed(rows) if r["id"] == key and r["reviewed_at"] == "2026-12-28")
            self.assertTrue(row["legal_temporal_checks"])
