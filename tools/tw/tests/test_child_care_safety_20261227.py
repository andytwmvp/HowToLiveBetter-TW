"""Preserve safety actions, source links and limits in child and disability care."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime


class ChildCareSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime(ROOT)
        cls.items = {i["id"]: i for i in runtime["items"]}

    def test_review_hashes_sources_and_pending(self):
        for key in ("TW-30-019", "TW-33-002", "TW-33-006", "TW-28-001"):
            with self.subTest(key=key):
                item = self.items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertEqual(review["source_reviewed_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])

    def test_actions_and_evidence_boundaries(self):
        child = self.items["TW-30-019"]["body"]
        self.assertIn("直接到醫院就醫", child)
        self.assertIn("第53條", child)
        self.assertIn("第11條", child)
        spinal = self.items["TW-33-002"]["body"]
        self.assertIn("存活至傷後一年", spinal)
        self.assertIn("撥110", spinal)
        regen = self.items["TW-33-006"]["body"]
        self.assertIn("中央核准並向地方登記", regen)
        review = json.loads((ROOT / "localization/reviews/TW-33-006.json").read_text())
        self.assertEqual(review["legal_temporal_checks"][0]["effective_at"], "2026-01-01")
        self.assertIn("避免自行快速補充大量熱量", self.items["TW-28-001"]["body"])
