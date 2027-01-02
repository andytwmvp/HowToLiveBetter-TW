"""保護限時進食、職場聽力、伴侶求助及海外安全的實質再審界線。"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class SafetyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        cls.items = {item["id"]: item for item in runtime["items"]}
        cls.sources = {source["id"]: source for source in runtime["sources"]}

    def test_reader_action_boundaries(self):
        cases = {
            "TW-06-026": ("意識清楚且能吞嚥", "15分鐘後再測", "不要餵食", "119", "不要自行停藥"),
            "TW-03-012": ("超過85分貝", "暴露劑量超過50%", "未滿100人", "不能用單次手機讀值", "警報"),
            "TW-10-004": ("立即有危險時撥110", "113", "年滿16歲", "未同居伴侶", "由法院依法判斷"),
            "TW-32-006": ("當地緊急服務", "+886-800-085-095", "移民署", "契約及保單", "文件驗證"),
        }
        for key, phrases in cases.items():
            with self.subTest(id=key):
                body = self.items[key]["body"]
                for phrase in phrases:
                    self.assertIn(phrase, body)

    def test_claims_keep_their_sources_and_limits(self):
        cases = {
            "TW-06-026": {"wn_time", "hypoglycemia_hospital_20270102", "fasting_risk_20270102"},
            "TW-03-012": {"noise_rules_20270102"},
            "TW-10-004": {"domestic_violence_law_20270102", "justice_113"},
            "TW-32-006": {"conscription_exit_20270102", "consular_hotline_20270102", "travel_alert_20270102"},
        }
        for key, required in cases.items():
            with self.subTest(id=key):
                item = self.items[key]
                self.assertTrue(required <= set(item["source_ids"]))
                for source_id in required:
                    self.assertIn(self.sources[source_id]["url"], item["body"])
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertTrue(review["frequency_assessment"])
