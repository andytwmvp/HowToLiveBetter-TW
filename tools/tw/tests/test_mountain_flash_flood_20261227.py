"""Verify stream-flood actions and warning scope without implying personal risk."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime


class MountainFlashFloodTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime(ROOT)
        cls.item = next(i for i in runtime["items"] if i["id"] == "TW-13-027")
        cls.review = json.loads((ROOT / "localization/reviews/TW-13-027.json").read_text())

    def test_actions_and_warning_limits(self):
        body = self.item["body"]
        for phrase in ("上游集水區", "往兩側較高處撤離", "不要沿河道往下游跑", "立即撥119",
                       "沒有收到手機警訊也不能保證安全", "不能換算個人遇險機率", "旅外沙漠或偏遠道路"):
            self.assertIn(phrase, body)
        stats = self.review["statistics_assessed"][-1]
        self.assertEqual(stats["issued_warnings"], 117)
        self.assertEqual(stats["denominator"], 90)
        self.assertIsNone(stats["numerator"])

    def test_review_and_sources_bound(self):
        digest = hashlib.sha256(self.item["body"].encode()).hexdigest()
        self.assertEqual(self.review["source_reviewed_sha256"], digest)
        self.assertEqual(self.review["source_ids"], self.item["source_ids"])
        self.assertFalse(self.review["professional_review"]["obtained"])
        bundle = ROOT / self.review["source_bundle_path"]
        self.assertEqual(self.review["source_bundle_sha256"], hashlib.sha256(bundle.read_bytes()).hexdigest())
