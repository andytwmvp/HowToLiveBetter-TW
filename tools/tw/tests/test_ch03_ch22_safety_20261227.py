"""Verify source-backed sleep, mental health and public safety rechecks."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit
from review_contract import validate_runtime

IDS = {"TW-03-018", "TW-03-027", "TW-22-003", "TW-22-004"}
BUNDLE = "localization/tw-edition/sources/ch03-ch22-safety-20261227.json"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class SafetyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime()
        cls.items = {item["id"]: item for item in runtime["items"]}
        cls.sources = {source["id"]: source for source in runtime["sources"]}
        cls.records = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]

    def test_recheck_evidence(self):
        for key in sorted(IDS):
            with self.subTest(id=key):
                item = self.items[key]
                review = read(f"localization/reviews/{key}.json")
                matching = [r for r in self.records if r["id"] == key
                            and r["after_sha256"] == review["target_sha256"]]
                self.assertTrue(matching)
                record = matching[-1]
                self.assertEqual(record["reviewed_at"], "2026-12-27")
                self.assertEqual(digest(item["body"].encode()), record["after_sha256"])
                self.assertEqual(digest((ROOT / BUNDLE).read_bytes()), record["source_bundle_sha256"])
                self.assertFalse(record["professional_review"]["obtained"])
                self.assertEqual(record["source_ids"], item["source_ids"])
                self.assertEqual({c["url"] for c in record["source_checks"]},
                                 {self.sources[s]["url"] for s in item["source_ids"]})
                audit.validate_recheck_history(ROOT, record, item)

    def test_reader_boundaries(self):
        for key, phrases in {
            "TW-03-018": ("不必等兩週", "119", "2026年12月31日"),
            "TW-03-027": ("停止駕駛", "69.5%", "不能推算全臺成人盛行率"),
            "TW-22-003": ("書面通知", "110", "113"),
            "TW-22-004": ("不要催吐", "第15條", "113", "不應延誤就醫"),
        }.items():
            for phrase in phrases:
                with self.subTest(id=key, phrase=phrase):
                    self.assertIn(phrase, self.items[key]["body"])


if __name__ == "__main__":
    unittest.main()
