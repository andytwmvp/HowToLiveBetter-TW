"""核對頭痛急症求援、版本鏈及來源。"""
import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime
from retroactive_audit import validate_recheck_history


class HeadacheEmergencyRecheckTests(unittest.TestCase):
    def test_emergency_action_and_evidence(self):
        runtime = validate_runtime()
        item = next(x for x in runtime["items"] if x["id"] == "TW-34-009")
        read = lambda path: json.loads((ROOT / path).read_text())
        review = read("localization/reviews/TW-34-009.json")
        register = read("localization/retroactive-review-register-20261019.json")
        row = next(x for x in reversed(register["substantive_rechecks"]) if x["id"] == item["id"])
        validate_recheck_history(ROOT, row, item)
        self.assertEqual(hashlib.sha256(item["body"].encode()).hexdigest(), review["target_sha256"])
        self.assertEqual((ROOT / item["target_path"]).read_text(), item["body"])
        warning = item["body"].split("## 頭痛警訊要先處理")[1].split("## ")[0]
        self.assertIn("劇烈頭痛，立即撥119", warning)
        self.assertIn("不要自行騎車或開車", warning)
        self.assertIn("頭痛持續加重", warning)
        self.assertIn("ch01_nfa_ambulance_use_guide_2018", item["source_ids"])
        self.assertFalse(review["professional_review"]["obtained"])
