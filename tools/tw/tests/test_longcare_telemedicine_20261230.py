"""核對長照給付附表與慢箋、通訊診療的適用界線。"""
import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT
from retroactive_audit import validate_recheck_history


def read(path):
    return json.loads((ROOT / path).read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


class LongcareTelemedicineTests(unittest.TestCase):
    def test_service_boundaries(self):
        items = {i["id"]: i for i in read("localization/tw-edition/runtime.json")["items"]}
        care = items["TW-17-007"]["body"]
        rx = items["TW-24-014"]["body"]
        for phrase in ("全日住宿式及團體家屋", "價格低於5,000元", "額度原則給付30%",
                       "6個月為一期", "兩組二擇一"):
            self.assertIn(phrase, care)
        for phrase in ("腹膜透析液可至三十一日", "法院裁定影本", "病情穩定的複診",
                       "管制藥品原則不得開立", "知情同意（急迫情形有例外）"):
            self.assertIn(phrase, rx)

    def test_review_history_and_sources(self):
        items = {i["id"]: i for i in read("localization/tw-edition/runtime.json")["items"]}
        sources = {s["id"]: s for s in read("localization/tw-edition/runtime.json")["sources"]}
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in ("TW-17-007", "TW-24-014"):
            with self.subTest(key=key):
                item = items[key]
                row = next(r for r in rows if r["id"] == key and r["reviewed_at"] == "2026-12-30")
                review = read(f"localization/reviews/{key}.json")
                self.assertEqual(row["after_sha256"], sha(item["body"].encode()))
                self.assertEqual((ROOT / item["target_path"]).read_text(), item["body"])
                self.assertEqual(row["source_checks"], review["source_checks"])
                self.assertEqual({c["url"] for c in row["source_checks"]},
                                 {sources[s]["url"] for s in item["source_ids"]})
                self.assertEqual(row["source_bundle_sha256"], sha((ROOT / row["source_bundle_path"]).read_bytes()))
                self.assertFalse(review["professional_review"]["obtained"])
                validate_recheck_history(ROOT, row, item)


if __name__ == "__main__":
    unittest.main()
