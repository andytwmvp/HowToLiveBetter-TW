"""核對租金補貼年度銜接、營業許可與契約責任。"""
import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT
from retroactive_audit import validate_recheck_history


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class RentalPermitsDepositsTests(unittest.TestCase):
    def test_reader_boundaries(self):
        items = {i["id"]: i for i in read("localization/tw-edition/runtime.json")["items"]}
        for key, phrases in {
            "TW-05-003": ("2027年1月1日", "至少2坪", "房屋稅籍", "續約", "審查結果"),
            "TW-12-007": ("領得許可文件", "營業前", "室內裝修業"),
            "TW-12-015": ("推定契約成立", "加倍返還", "不可歸責", "過高時法院得酌減"),
            "TW-12-003": ("不足額負連帶責任", "繳清股份", "法人地位", "個人另簽保證"),
        }.items():
            for phrase in phrases:
                with self.subTest(key=key, phrase=phrase):
                    self.assertIn(phrase, items[key]["body"])

    def test_history_and_source_contract(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {i["id"]: i for i in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in ("TW-05-003", "TW-12-007", "TW-12-015", "TW-12-003"):
            with self.subTest(key=key):
                item = items[key]
                row = next(r for r in reversed(rows) if r["id"] == key)
                review = read(f"localization/reviews/{key}.json")
                self.assertEqual(row["after_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
                self.assertEqual((ROOT / item["target_path"]).read_text(encoding="utf-8"), item["body"])
                self.assertEqual(row["source_checks"], review["source_checks"])
                self.assertEqual({x["url"] for x in row["source_checks"]},
                                 {sources[s]["url"] for s in item["source_ids"]})
                self.assertFalse(review["professional_review"]["obtained"])
                validate_recheck_history(ROOT, row, item)


if __name__ == "__main__":
    unittest.main()
