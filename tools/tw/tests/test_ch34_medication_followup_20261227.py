"""Check medication follow-up evidence and reader safety boundaries."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit
from review_contract import validate_runtime

IDS = {"TW-34-007", "TW-34-010", "TW-34-011"}
REGISTER = "localization/retroactive-review-register-20261019.json"
BUNDLE = "localization/tw-edition/sources/ch34-medication-followup-20261227.json"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class MedicationFollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime()
        cls.items = {item["id"]: item for item in runtime["items"]}
        cls.sources = {source["id"]: source for source in runtime["sources"]}
        cls.records = read(REGISTER)["substantive_rechecks"]

    def test_evidence_and_current_content(self):
        for key in sorted(IDS):
            with self.subTest(id=key):
                item = self.items[key]
                review = read(f"localization/reviews/{key}.json")
                records = [r for r in self.records if r["id"] == key
                           and r["after_sha256"] == review["target_sha256"]]
                self.assertTrue(records)
                record = records[-1]
                self.assertEqual(record["reviewed_at"], "2026-12-27")
                self.assertEqual(digest(item["body"].encode()), record["after_sha256"])
                self.assertEqual(digest((ROOT / BUNDLE).read_bytes()), record["source_bundle_sha256"])
                self.assertFalse(record["professional_review"]["obtained"])
                self.assertEqual(record["source_ids"], item["source_ids"])
                self.assertEqual({check["url"] for check in record["source_checks"]},
                                 {self.sources[s]["url"] for s in item["source_ids"]})
                audit.validate_recheck_history(ROOT, record, item)

    def test_reader_safety_boundaries(self):
        for key, phrases in {
            "TW-34-007": ("不能證明細菌感染", "呼吸窘迫", "不是普通感冒專屬統計"),
            "TW-34-010": ("不要催吐", "不要把散裝針頭", "並非全臺兒童誤食剩藥的發生率"),
            "TW-34-011": ("只適用於這項產品", "不要自行停藥", "不提供發生率或個人百分比"),
        }.items():
            for phrase in phrases:
                with self.subTest(id=key, phrase=phrase):
                    self.assertIn(phrase, self.items[key]["body"])


if __name__ == "__main__":
    unittest.main()
