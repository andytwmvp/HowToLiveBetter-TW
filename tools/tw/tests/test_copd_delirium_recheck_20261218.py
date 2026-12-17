"""肺阻塞出院與長者急性混亂再審的正文及來源契約。"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime
from retroactive_audit import validate_recheck_history


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class CopdDeliriumRecheckTests(unittest.TestCase):
    def test_current_rechecks(self):
        runtime = validate_runtime()
        items = {row["id"]: row for row in runtime["items"]}
        sources = {row["id"]: row for row in runtime["sources"]}
        register = read("localization/retroactive-review-register-20261019.json")
        for key in ("TW-16-012", "TW-17-013"):
            with self.subTest(key=key):
                item = items[key]
                review = read(f"localization/reviews/{key}.json")
                row = next(r for r in reversed(register["substantive_rechecks"]) if r["id"] == key)
                self.assertEqual((ROOT / item["target_path"]).read_text(encoding="utf-8"), item["body"])
                self.assertEqual(hashlib.sha256(item["body"].encode()).hexdigest(), row["after_sha256"])
                self.assertEqual(review["target_sha256"], row["after_sha256"])
                self.assertEqual({c["url"] for c in review["source_checks"]},
                                 {sources[s]["url"] for s in item["source_ids"]})
                self.assertFalse(review["professional_review"]["obtained"])
                validate_recheck_history(ROOT, row, item)
        copd = items["TW-16-012"]["body"]
        self.assertLess(copd.index("立即撥119"), copd.index("費用與事件頻率"))
        for term in ("1至4週", "12至16週", "備援氧氣設備", "不自行調高"):
            self.assertIn(term, copd)
        delirium = items["TW-17-013"]["body"]
        self.assertLess(delirium.index("應立即就醫"), delirium.index("台灣統計"))
        for term in ("症狀波動", "1966", "7.99%", "不是新發率"):
            self.assertIn(term, delirium)


if __name__ == "__main__":
    unittest.main()
