"""核對阿卡波糖低血糖處置與歷史來源鏈。"""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
from retroactive_audit import validate_recheck_history
from review_contract import validate_runtime


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class AcarboseRecheckTests(unittest.TestCase):
    def test_action_and_evidence(self):
        runtime = validate_runtime()
        item = next(x for x in runtime["items"] if x["id"] == "TW-13-017")
        review = read("localization/reviews/TW-13-017.json")
        register = read("localization/retroactive-review-register-20261019.json")
        record = next(x for x in reversed(register["substantive_rechecks"])
                      if x["id"] == item["id"] and x["reviewed_at"] == "2026-12-27")
        body = item["body"]
        self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), record["after_sha256"])
        self.assertEqual((ROOT / item["target_path"]).read_text(encoding="utf-8"), body)
        self.assertIn("服用阿卡波糖", body)
        self.assertIn("蔗糖的分解會變慢", body)
        self.assertIn("不要餵食、灌水", body)
        self.assertIn("立即撥119", body)
        self.assertEqual(review["source_checks"], record["source_checks"])
        self.assertFalse(record["professional_review"]["obtained"])
        self.assertEqual(len(record["new_source_ids"]), 2)
        validate_recheck_history(ROOT, record, item)


if __name__ == "__main__":
    unittest.main()
