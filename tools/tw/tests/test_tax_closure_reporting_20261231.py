"""核對營業稅、網路賣家、清算與公司資訊申報。"""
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


class TaxClosureReportingTests(unittest.TestCase):
    def test_reader_boundaries(self):
        items = {i["id"]: i for i in read("localization/tw-edition/runtime.json")["items"]}
        for key, phrases in {
            "TW-12-012": ("不論有無銷售額", "次期開始15日內", "同一年度內不得變更"),
            "TW-12-013": ("2025年1月1日", "貨物每月10萬元", "勞務每月5萬元", "當月達起徵點", "自用物品"),
            "TW-12-023": ("合併、分割或破產", "核准文書發文日次日起45日", "清算結束日起30日", "小規模"),
            "TW-12-025": ("超過百分之十", "15日內", "3月1日至31日", "停業公司"),
        }.items():
            for phrase in phrases:
                with self.subTest(key=key, phrase=phrase):
                    self.assertIn(phrase, items[key]["body"])

    def test_history_and_source_contract(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {i["id"]: i for i in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in ("TW-12-012", "TW-12-013", "TW-12-023", "TW-12-025"):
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
