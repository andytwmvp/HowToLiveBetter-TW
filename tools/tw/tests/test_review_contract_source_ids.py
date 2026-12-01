"""審閱來源 ID 清單若存在，必須與正式 runtime 引用一致。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import validate_review_source_ids


class ReviewSourceIdContractTests(unittest.TestCase):
    def test_legacy_review_without_source_ids_remains_compatible(self):
        validate_review_source_ids({"id": "TW-01-001"}, {"source_ids": ["s1"]})

    def test_matching_review_source_ids_are_accepted(self):
        validate_review_source_ids(
            {"source_ids": ["s1", "s2"]},
            {"source_ids": ["s1", "s2"]},
        )

    def test_stale_missing_extra_and_reordered_ids_are_rejected(self):
        expected = ["s1", "s2"]
        for actual in (["old-s1", "old-s2"], ["s1"], ["s1", "s2", "s3"], ["s2", "s1"]):
            with self.subTest(actual=actual), self.assertRaisesRegex(
                ValueError, "審閱來源ID與正式閱讀資料引用不一致"
            ):
                validate_review_source_ids({"source_ids": actual}, {"source_ids": expected})


if __name__ == "__main__":
    unittest.main()
