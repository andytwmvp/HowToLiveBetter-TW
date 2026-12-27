"""Check evidence and reader safeguards for rehabilitation and newborn rechecks."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit
from review_contract import validate_runtime

IDS = {"TW-27-013", "TW-33-005", "TW-33-016", "TW-33-021"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class RehabNewbornRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime()
        cls.items = {x["id"]: x for x in runtime["items"]}
        cls.sources = {x["id"]: x for x in runtime["sources"]}
        cls.records = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]

    def test_evidence(self):
        for key in sorted(IDS):
            with self.subTest(id=key):
                item = self.items[key]
                review = read(f"localization/reviews/{key}.json")
                row = next(r for r in reversed(self.records) if r["id"] == key)
                self.assertEqual(hashlib.sha256(item["body"].encode()).hexdigest(), row["after_sha256"])
                self.assertEqual(review["target_sha256"], row["after_sha256"])
                self.assertEqual(row["source_ids"], item["source_ids"])
                self.assertEqual({c["url"] for c in row["source_checks"]},
                                 {self.sources[s]["url"] for s in item["source_ids"]})
                self.assertFalse(row["professional_review"]["obtained"])
                audit.validate_recheck_history(ROOT, row, item)

    def test_reader_boundaries(self):
        for key, phrases in {
            "TW-27-013": ("48小時", "750元", "3個月內", "6個月前", "119"),
            "TW-33-005": ("119", "減壓", "不要按摩", "腳跟懸空"),
            "TW-33-016": ("119", "24小時", "門診復健"),
            "TW-33-021": ("119", "自主神經異常反射", "不要自行拔管", "腎功能"),
        }.items():
            for phrase in phrases:
                with self.subTest(id=key, phrase=phrase):
                    self.assertIn(phrase, self.items[key]["body"])


if __name__ == "__main__":
    unittest.main()
