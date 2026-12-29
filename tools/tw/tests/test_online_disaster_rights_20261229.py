"""網路言論、消費申訴及災情與墜物指引的證據契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class OnlineDisasterRightsTests(unittest.TestCase):
    def test_scopes_and_references(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        cases = {
            "TW-08-016": ("表意脈絡", "合理查證", "2019年12月25日"),
            "TW-08-022": ("十五日", "1950", "私人間交易"),
            "TW-09-001": ("119", "第53條", "無法確認"),
            "TW-09-009": ("119", "第27條", "第50條"),
        }
        for key, phrases in cases.items():
            with self.subTest(id=key):
                item = items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertEqual(review["after_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
                self.assertFalse(review["professional_review"]["obtained"])
                for phrase in phrases:
                    self.assertIn(phrase, item["body"])
