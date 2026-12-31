"""核對刑事救濟、補償、勞動調解與賭債的適用界線。"""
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


class LegalRemediesTests(unittest.TestCase):
    def test_reader_boundaries(self):
        items = {i["id"]: i for i in read("localization/tw-edition/runtime.json")["items"]}
        for key, phrases in {
            "TW-08-012": ("行政調解免費", "扶助有資格條件"),
            "TW-08-035": ("二年內", "第1條第7款", "逾五年不得請求", "附處分書"),
            "TW-08-039": ("十日內", "第253條或第253條之1", "不得聲請再議"),
            "TW-08-044": ("連帶責任", "廢棄發回", "不能據此認定"),
        }.items():
            for phrase in phrases:
                with self.subTest(key=key, phrase=phrase):
                    self.assertIn(phrase, items[key]["body"])

    def test_history_and_source_contract(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {i["id"]: i for i in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in ("TW-08-012", "TW-08-035", "TW-08-039", "TW-08-044"):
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
