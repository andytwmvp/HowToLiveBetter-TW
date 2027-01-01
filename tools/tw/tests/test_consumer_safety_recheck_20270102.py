"""核對訂閱、健身契約、網購解除權與直播廣告的行動界線。"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class ConsumerSafetyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        cls.items = {item["id"]: item for item in runtime["items"]}
        cls.sources = {source["id"]: source for source in runtime["sources"]}

    def test_reader_action_boundaries(self):
        cases = {
            "TW-05-001": ("信用卡", "取消成功", "刪除應用程式", "扣款"),
            "TW-05-021": ("三日以上", "未使用服務", "退費", "教練", "第19條", "履約保障"),
            "TW-05-029": ("七日", "書面通知", "合理例外", "事先同意", "企業經營者", "165"),
            "TW-05-030": ("直播", "平台", "消保官", "十五日", "可能是廣告主", "1950"),
        }
        for key, phrases in cases.items():
            with self.subTest(id=key):
                for phrase in phrases:
                    self.assertIn(phrase, self.items[key]["body"])

    def test_evidence_and_professional_limits(self):
        cases = {
            "TW-05-001": {"ct_subscription_cpc", "tw05_cpc_dispute_process"},
            "TW-05-021": {"ct_fitness_law", "gym_coach_20270102", "ct_consumer_law"},
            "TW-05-029": {"ct_consumer_law", "distance_exceptions_20270102"},
            "TW-05-030": {"ftc_online_ads_20270102", "tw05_cpc_dispute_process"},
        }
        for key, required in cases.items():
            with self.subTest(id=key):
                item = self.items[key]
                self.assertTrue(required <= set(item["source_ids"]))
                for sid in required:
                    self.assertIn(self.sources[sid]["url"], item["body"])
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertTrue(review["frequency_assessment"])
