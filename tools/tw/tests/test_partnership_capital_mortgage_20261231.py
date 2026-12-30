"""核對創業資金、場所登記、合夥與房貸清償。"""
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


class PartnershipCapitalMortgageTests(unittest.TestCase):
    def test_reader_boundaries(self):
        items = {i["id"]: i for i in read("localization/tw-edition/runtime.json")["items"]}
        for key, phrases in {
            "TW-12-001": ("六個月", "實際需求", "收款延後"),
            "TW-12-006": ("不代表土地及建物用途合法", "設立登記後30日內"),
            "TW-12-028": ("兩個月前通知", "不可歸責於自己", "不足額負連帶責任"),
            "TW-05-028": ("不含正常攤還部分", "逐年遞減", "書面試算"),
        }.items():
            for phrase in phrases:
                with self.subTest(key=key, phrase=phrase):
                    self.assertIn(phrase, items[key]["body"])

    def test_history_and_source_contract(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {i["id"]: i for i in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in ("TW-12-001", "TW-12-006", "TW-12-028", "TW-05-028"):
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
