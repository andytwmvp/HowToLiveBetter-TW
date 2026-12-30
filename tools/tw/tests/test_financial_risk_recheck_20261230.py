"""核對槓桿、跨境所得與籌資的適用界線及審閱歷史。"""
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


class FinancialRiskRecheckTests(unittest.TestCase):
    def test_reader_boundaries(self):
        items = {i["id"]: i for i in read("localization/tw-edition/runtime.json")["items"]}
        for key, phrases in {
            "TW-05-016": ("代為沖銷", "仍可能欠款", "現金買進ETF", "信用交易追繳風險"),
            "TW-05-038": ("100萬元不代表一定須繳", "750萬元", "大陸地區來源所得另依兩岸條例"),
            "TW-12-026": ("除法律另有規定外", "停止新增收款", "沒有可一概適用的安全金額"),
        }.items():
            for phrase in phrases:
                self.assertIn(phrase, items[key]["body"])

    def test_history_and_source_contract(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {i["id"]: i for i in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in ("TW-05-016", "TW-05-038", "TW-12-026"):
            with self.subTest(key=key):
                item = items[key]
                row = next(r for r in reversed(rows) if r["id"] == key)
                review = read(f"localization/reviews/{key}.json")
                self.assertEqual(row["after_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
                self.assertEqual((ROOT / item["target_path"]).read_text(), item["body"])
                self.assertEqual(row["source_checks"], review["source_checks"])
                self.assertEqual({x["url"] for x in row["source_checks"]},
                                 {sources[s]["url"] for s in item["source_ids"]})
                self.assertFalse(review["professional_review"]["obtained"])
                validate_recheck_history(ROOT, row, item)


if __name__ == "__main__":
    unittest.main()
