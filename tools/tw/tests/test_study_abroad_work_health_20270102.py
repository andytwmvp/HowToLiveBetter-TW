"""留學工作、學籍與醫療費用的適用條件。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class StudyAbroadWorkHealthTests(unittest.TestCase):
    def test_conditions_and_reader_actions(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        cases = {
            "TW-32-003": ("20小時", "24小時", "10小時", "48小時", "週一", "授權"),
            "TW-32-004": ("停止工作", "150日", "罷工", "英國", "可能被取消"),
            "TW-32-007": ("抵達澳洲", "豁免", "拒絕簽證", "投保證明"),
            "TW-32-008": ("776英鎊", "簽證期間", "另計", "境內", "境外"),
        }
        for key, phrases in cases.items():
            with self.subTest(id=key):
                item = items[key]
                for phrase in phrases:
                    self.assertIn(phrase, item["body"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], item["body"])
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertEqual(review["target_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
                self.assertFalse(review["professional_review"]["obtained"])
