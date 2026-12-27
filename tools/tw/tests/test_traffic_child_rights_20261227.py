"""Check traffic, fraud and child protection review evidence."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime


class TrafficChildRightsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = {i["id"]: i for i in validate_runtime(ROOT)["items"]}

    def test_review_hash_and_sources(self):
        for key in ("TW-08-001", "TW-08-002", "TW-09-018", "TW-09-020", "TW-09-028"):
            with self.subTest(key=key):
                item = self.items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertEqual(review["target_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])

    def test_action_and_evidence_boundaries(self):
        self.assertIn("公里數及方向", self.items["TW-08-001"]["body"])
        self.assertIn("二小時內派員", self.items["TW-08-002"]["body"])
        self.assertIn("未滿18歲", self.items["TW-09-018"]["body"])
        self.assertIn("必要時可緊急安置", self.items["TW-09-020"]["body"])
        self.assertNotIn("0004546/0078042", self.items["TW-09-028"]["body"])
        for key in ("TW-08-001", "TW-08-002", "TW-09-028"):
            review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
            self.assertTrue(review["statistics_assessed"])
            self.assertTrue(all(s["limitations"] and s["denominator"] for s in review["statistics_assessed"]))
