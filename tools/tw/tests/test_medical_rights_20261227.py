"""Check urgent eye symptoms and mental-health admission rights."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime


class MedicalRightsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime(ROOT)
        cls.items = {i["id"]: i for i in runtime["items"]}
        cls.keys = ("TW-28-003", "TW-30-006", "TW-33-003")

    def test_review_hashes_and_pending_status(self):
        for key in self.keys:
            with self.subTest(key=key):
                item = self.items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertEqual(review["source_reviewed_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])

    def test_actions_and_legal_dates(self):
        filler = self.items["TW-28-003"]["body"]
        self.assertIn("不要等待回電才就醫", filler)
        self.assertIn("立即撥119", filler)
        self.assertIn("不要等下次例行檢查", self.items["TW-30-006"]["body"])
        mental = self.items["TW-33-003"]["body"]
        self.assertIn("免徵裁判費", mental)
        self.assertIn("司法院提供的家事聲請狀", mental)
        review = json.loads((ROOT / "localization/reviews/TW-33-003.json").read_text())
        self.assertEqual(review["legal_temporal_checks"][0]["effective_at"], "2026-08-01")
        self.assertEqual(review["legal_temporal_checks"][0]["announced_at"], "2022-12-14")
