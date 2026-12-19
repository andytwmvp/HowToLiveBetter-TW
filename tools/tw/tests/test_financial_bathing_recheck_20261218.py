"""金融消費與酒後泡湯再審的來源及版本契約。"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit
from review_contract import validate_runtime


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class FinancialBathingRecheckTests(unittest.TestCase):
    def test_rechecks_bind_runtime_sources_and_previous_versions(self):
        runtime = validate_runtime(ROOT)
        items = {x["id"]: x for x in runtime["items"]}
        sources = {x["id"]: x for x in runtime["sources"]}
        records = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for id in ("TW-05-006", "TW-05-010", "TW-05-042", "TW-22-011"):
            with self.subTest(id=id):
                item = items[id]
                review = read(f"localization/reviews/{id}.json")
                record = next(r for r in reversed(records) if r["id"] == id)
                digest = hashlib.sha256(item["body"].encode()).hexdigest()
                self.assertEqual(review["target_sha256"], digest)
                self.assertEqual(record["after_sha256"], digest)
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                for check in review["source_checks"]:
                    self.assertEqual(sources[check["source_id"]]["url"], check["url"])
                audit.validate_recheck_history(ROOT, record, item)

    def test_actions_and_evidence_limits(self):
        items = {x["id"]: x["body"] for x in validate_runtime(ROOT)["items"]}
        self.assertIn("電子支付或虛擬資產服務", items["TW-05-006"])
        self.assertIn("停用未申請的服務", items["TW-05-010"])
        self.assertIn("留存收件證明", items["TW-05-042"])
        self.assertIn("不是每次使用三溫暖的風險", items["TW-22-011"])
        self.assertIn("在協助下安全離開", items["TW-22-011"])
