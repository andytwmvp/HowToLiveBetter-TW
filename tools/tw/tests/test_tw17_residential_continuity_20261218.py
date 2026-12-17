"""住宿式服務補助跨年度銜接及歷史契約。"""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
from review_contract import validate_runtime
from retroactive_audit import validate_recheck_history


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class ResidentialContinuityTests(unittest.TestCase):
    def test_current_review_and_source_contract(self):
        runtime = validate_runtime()
        item = next(i for i in runtime["items"] if i["id"] == "TW-17-011")
        stage = read("localization/tw17-residential-continuity-20261218.json")
        row = stage["items"][0]
        register = read("localization/retroactive-review-register-20261019.json")
        self.assertIn(row, register["substantive_rechecks"])
        self.assertEqual(row["reviewed_at"], item["reviewed_at"])
        self.assertEqual(row["after_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
        self.assertEqual(stage["source_bundle_sha256"],
                         hashlib.sha256((ROOT / stage["source_bundle_path"]).read_bytes()).hexdigest())
        self.assertFalse(row["professional_review"]["obtained"])
        validate_recheck_history(ROOT, row, item)
        for phrase in ("2026年12月16日", "2027年", "重新申請", "住院達一半以上",
                       "尚未入住不能先申請", "按月認列不表示每月撥款", "2028年底"):
            self.assertIn(phrase, item["body"])


if __name__ == "__main__":
    unittest.main()
