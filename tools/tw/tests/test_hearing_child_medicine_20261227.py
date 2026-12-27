"""Check hearing, child health and medication safety review contracts."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime


class HearingChildMedicineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = {i["id"]: i for i in validate_runtime(ROOT)["items"]}

    def test_review_hashes_sources_and_pending(self):
        for key in ("TW-33-017", "TW-33-008", "TW-30-001", "TW-28-006"):
            with self.subTest(key=key):
                item = self.items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertEqual(review["source_reviewed_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])

    def test_urgent_actions_and_statistics_limits(self):
        self.assertIn("立即撥119", self.items["TW-33-017"]["body"])
        self.assertIn("不能保證預防失智", self.items["TW-33-017"]["body"])
        self.assertIn("不是全國兒童確診比例", self.items["TW-33-008"]["body"])
        self.assertIn("應立即到急診", self.items["TW-30-001"]["body"])
        self.assertIn("不要自行扳動", self.items["TW-30-001"]["body"])
        self.assertIn("不能當成副作用發生率", self.items["TW-28-006"]["body"])
