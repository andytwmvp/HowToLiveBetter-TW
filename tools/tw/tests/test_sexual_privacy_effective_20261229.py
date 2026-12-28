"""性影像案件的施行日期及告訴程序須與引用一致。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class SexualPrivacyEffectiveTests(unittest.TestCase):
    def test_dates_procedure_and_evidence(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        for key, article in (("TW-09-004", "319條之3"), ("TW-09-012", "319條之1")):
            with self.subTest(id=key):
                item = items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertIn(article, item["body"])
                for phrase in ("2月10日", "告訴乃論", "六個月", "知悉犯人"):
                    self.assertIn(phrase, item["body"])
                self.assertEqual(review["after_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
                self.assertIn("sexual_privacy_effective_moj_20261229", item["source_ids"])
                self.assertIn("sexual_privacy_complaint_20261229", item["source_ids"])
                self.assertTrue(any(c["published_at"] == "2023-02-08" and
                                    c["effective_at"] == "2023-02-10"
                                    for c in review["legal_temporal_checks"]))
                self.assertFalse(review["professional_review"]["obtained"])
