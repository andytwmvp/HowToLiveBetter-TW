"""白內障、掛號廣告與慢箋再審的證據及安全界線。"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime
from retroactive_audit import validate_recheck_history


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class BookingCataractPrescriptionTests(unittest.TestCase):
    def test_review_history_and_reader_boundaries(self):
        runtime = validate_runtime()
        items = {item["id"]: item for item in runtime["items"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        rows = load("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in ("TW-17-009", "TW-24-003", "TW-16-002"):
            with self.subTest(key=key):
                item = items[key]
                review = load(f"localization/reviews/{key}.json")
                row = next(r for r in reversed(rows) if r["id"] == key)
                validate_recheck_history(ROOT, row, item)
                self.assertEqual(hashlib.sha256(item["body"].encode()).hexdigest(), row["after_sha256"])
                self.assertEqual(review["target_sha256"], row["after_sha256"])
                self.assertEqual(review["source_checks"], row["source_checks"])
                self.assertEqual({c["url"] for c in review["source_checks"]},
                                 {sources[s]["url"] for s in item["source_ids"]})
                self.assertFalse(review["professional_review"]["obtained"])
        cataract = items["TW-17-009"]["body"]
        self.assertLess(cataract.index("立即至急診"), cataract.index("事件頻率"))
        for term in ("處置前二日", "收據及差額明細", "立即返院或就醫"):
            self.assertIn(term, cataract)
        booking = items["TW-24-003"]["body"]
        for term in ("2025年12月18日", "第84條", "第104條", "不能只看「代掛」字眼", "簡訊驗證碼"):
            self.assertIn(term, booking)
        prescription = items["TW-16-002"]["body"]
        for term in ("第24條", "屆滿前十日內", "第25條", "出具切結文件", "不當然符合"):
            self.assertIn(term, prescription)


if __name__ == "__main__":
    unittest.main()
