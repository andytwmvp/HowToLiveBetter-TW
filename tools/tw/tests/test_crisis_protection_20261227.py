"""Check crisis response, consent and protection-order evidence contracts."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime


class CrisisProtectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = {i["id"]: i for i in validate_runtime(ROOT)["items"]}

    def test_review_sources_and_hashes(self):
        for key in ("TW-08-014", "TW-08-015", "TW-08-031", "TW-08-032", "TW-08-043"):
            with self.subTest(key=key):
                item = self.items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertEqual(review["source_reviewed_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])

    def test_safety_and_legal_boundaries(self):
        self.assertIn("撥119", self.items["TW-08-014"]["body"])
        self.assertIn("向法院聲請裁定", self.items["TW-08-015"]["body"])
        self.assertIn("任何時候都可撤回同意", self.items["TW-08-031"]["body"])
        self.assertIn("聯絡銀行", self.items["TW-08-032"]["body"])
        protection = self.items["TW-08-043"]["body"]
        self.assertIn("住居所保密", protection)
        self.assertIn("影印或鑑定等費用可能另計", protection)
        review = json.loads((ROOT / "localization/reviews/TW-08-015.json").read_text())
        self.assertEqual(review["legal_temporal_checks"][0]["effective_at"], "2026-08-01")
