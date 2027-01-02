"""離職工資、營業秘密、競業及職務著作的適用界線。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class EmploymentRightsRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        cls.items = {item["id"]: item for item in runtime["items"]}
        cls.sources = {source["id"]: source for source in runtime["sources"]}

    def test_reader_action_boundaries(self):
        cases = {
            "TW-11-006": ("撤銷", "第359條", "工資", "調解", "民事程序"),
            "TW-11-007": ("第13條之一", "意圖", "合理保密措施", "第11條", "授權"),
            "TW-11-012": ("第9條之一", "二年", "50%", "一次預付", "調解", "在職期間"),
            "TW-11-013": ("第11條", "著作財產權", "契約", "書面確認", "授權"),
        }
        for key, phrases in cases.items():
            with self.subTest(id=key):
                for phrase in phrases:
                    self.assertIn(phrase, self.items[key]["body"])

    def test_sources_and_review_boundaries(self):
        cases = {
            "TW-11-006": {"tw11_criminal", "tw11_wage", "tw11_mediation"},
            "TW-11-007": {"tw11_trade_secret", "tipo_employee_copyright_20270102"},
            "TW-11-012": {"tw11_labor", "tw11_labor_rules", "mol_noncompete_20270102"},
            "TW-11-013": {"tw11_trade_secret", "tipo_employee_copyright_20270102"},
        }
        for key, required in cases.items():
            with self.subTest(id=key):
                item = self.items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertTrue(required <= set(item["source_ids"]))
                for sid in required:
                    self.assertIn(self.sources[sid]["url"], item["body"])
                self.assertEqual(review["target_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertTrue(review["frequency_assessment"])
