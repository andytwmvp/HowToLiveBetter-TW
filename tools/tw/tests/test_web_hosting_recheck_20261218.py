"""網站代管選擇的來源與版本契約。"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit
from review_contract import validate_runtime


class WebHostingRecheckTests(unittest.TestCase):
    def test_review_preserves_history_and_sources(self):
        runtime = validate_runtime(ROOT)
        item = next(x for x in runtime["items"] if x["id"] == "TW-26-011")
        review = json.loads((ROOT / "localization/reviews/TW-26-011.json").read_text())
        register = json.loads((ROOT / "localization/retroactive-review-register-20261019.json").read_text())
        record = next(x for x in reversed(register["substantive_rechecks"]) if x["id"] == item["id"])
        sources = {x["id"]: x for x in runtime["sources"]}
        self.assertEqual(review["target_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
        self.assertEqual(review["source_ids"], item["source_ids"])
        self.assertEqual({sources[x]["url"] for x in item["source_ids"]},
                         {x["url"] for x in review["source_checks"]})
        self.assertFalse(review["professional_review"]["obtained"])
        self.assertEqual({x["id"] for x in record["retired_sources"]}, {"ransomware", "govai"})
        audit.validate_recheck_history(ROOT, record, item)

    def test_recovery_and_legal_scope(self):
        runtime = validate_runtime(ROOT)
        body = next(x["body"] for x in runtime["items"] if x["id"] == "TW-26-011")
        for phrase in ("多因素驗證", "實際還原", "特定非公務機關", "施行日期由行政院另定"):
            self.assertIn(phrase, body)
