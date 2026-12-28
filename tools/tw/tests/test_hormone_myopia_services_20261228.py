import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class HormoneMyopiaServicesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        cls.items = {item["id"]: item for item in runtime["items"]}

    def test_cosmetic_service_and_effective_date(self):
        body = self.items["TW-28-002"]["body"]
        for text in ("衛福部美容醫學查詢系統", "2026年1月1日", "過渡規定"):
            self.assertIn(text, body)
        review = json.loads((ROOT / "localization/reviews/TW-28-002.json").read_text())
        self.assertEqual(review["legal_temporal_checks"][0]["effective_at"], "2026-01-01")

    def test_hormone_risks_and_emergency(self):
        body = self.items["TW-28-007"]["body"]
        for text in ("口服", "血栓", "119", "勿自行調整"):
            self.assertIn(text, body)

    def test_myopia_control_and_referral(self):
        for id in ("TW-30-009", "TW-30-012"):
            body = self.items[id]["body"]
            for text in ("atropine", "角膜塑型片"):
                self.assertIn(text, body)
        self.assertIn("立即就醫", self.items["TW-30-012"]["body"])
        self.assertIn("無法靠這些方式恢復", self.items["TW-30-009"]["body"])
