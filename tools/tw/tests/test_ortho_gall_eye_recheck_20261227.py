"""核對骨科、膽道、眼科與輸液再審的來源與正文契約。"""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
IDS = ("TW-06-016", "TW-06-020", "TW-06-030", "TW-06-035", "TW-30-002")


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class OrthoGallEyeRecheckTests(unittest.TestCase):
    def test_latest_rechecks_match_reader_and_sources(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {item["id"]: item for item in runtime["items"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        records = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in IDS:
            with self.subTest(key=key):
                item = items[key]
                row = next(r for r in reversed(records) if r["id"] == key)
                review = read("localization/reviews/" + key + ".json")
                body = (ROOT / item["target_path"]).read_bytes()
                digest = hashlib.sha256(body).hexdigest()
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(digest, row["after_sha256"])
                self.assertEqual(digest, review["source_reviewed_sha256"])
                self.assertEqual(row["source_checks"], review["source_checks"])
                self.assertEqual({sources[s]["url"] for s in item["source_ids"]},
                                 {check["url"] for check in review["source_checks"]})
                self.assertFalse(review["professional_review"]["obtained"])

    def test_clinical_warning_and_study_limits(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {item["id"]: item["body"] for item in runtime["items"]}
        for key, terms in {
            "TW-06-016": ("立即到急診", "619名成人", "未評估黃斑部"),
            "TW-06-020": ("不必等三種症狀", "打119"),
            "TW-06-030": ("立即到急診", "不要自行拆除"),
            "TW-06-035": ("立即打119", "不自行調整速度"),
            "TW-30-002": ("38/51人", "27/65人", "不能直接當作"),
        }.items():
            for term in terms:
                self.assertIn(term, items[key])


if __name__ == "__main__":
    unittest.main()
