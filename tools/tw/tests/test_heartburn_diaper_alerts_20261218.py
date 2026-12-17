"""胃部不適與尿布疹的警訊須在等待或自行處理前辨識。"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime
from retroactive_audit import validate_recheck_history


class HeartburnDiaperAlertsTests(unittest.TestCase):
    def test_evidence_and_urgent_actions(self):
        runtime = validate_runtime()
        items = {item["id"]: item for item in runtime["items"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        register = json.loads((ROOT / "localization/retroactive-review-register-20261019.json").read_text())
        for key in ("TW-34-006", "TW-20-010"):
            with self.subTest(key=key):
                item = items[key]
                row = next(r for r in reversed(register["substantive_rechecks"]) if r["id"] == key)
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                validate_recheck_history(ROOT, row, item)
                self.assertEqual(hashlib.sha256(item["body"].encode()).hexdigest(), row["after_sha256"])
                self.assertEqual(review["source_checks"], row["source_checks"])
                self.assertEqual({c["url"] for c in review["source_checks"]},
                                 {sources[s]["url"] for s in item["source_ids"]})
                self.assertFalse(review["professional_review"]["obtained"])
        heart = items["TW-34-006"]["body"]
        for term in ("上腹部不適合併喘", "立即撥119", "不要先吃胃藥", "部分人胸痛不明顯"):
            self.assertIn(term, heart)
        diaper = items["TW-20-010"]["body"]
        for term in ("膿液", "嚴重破皮", "紅腫熱痛", "不必等滿三天"):
            self.assertIn(term, diaper)


if __name__ == "__main__":
    unittest.main()
