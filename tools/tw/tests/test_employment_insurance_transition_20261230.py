"""就業保險修法公布、施行與失業及職訓銜接。"""
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime
from retroactive_audit import validate_recheck_history


def read(path):
    return json.loads((ROOT / path).read_text())


class EmploymentInsuranceTransitionTests(unittest.TestCase):
    def test_review_evidence_and_history(self):
        rt = validate_runtime()
        sources = {s["id"]: s for s in rt["sources"]}
        manifest = {e["id"]: e for e in read("localization/manifest.json")["entries"]}
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in ("TW-19-017", "TW-07-013"):
            with self.subTest(key=key):
                item = next(i for i in rt["items"] if i["id"] == key)
                review = read(f"localization/reviews/{key}.json")
                row = next(r for r in reversed(rows) if r["id"] == key)
                self.assertEqual(item["body"], (ROOT / item["target_path"]).read_text())
                self.assertEqual(hashlib.sha256(item["body"].encode()).hexdigest(), row["after_sha256"])
                self.assertEqual(review["target_sha256"], row["after_sha256"])
                self.assertEqual(manifest[key]["sources"], item["source_ids"])
                urls = {sources[s]["url"] for s in item["source_ids"]}
                self.assertEqual(urls, {c["url"] for c in review["source_checks"]})
                self.assertEqual(urls, set(re.findall(r"\]\((https?://[^)]+)\)", item["body"])))
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(review["legal_temporal_checks"][0]["effective_at"], "2027-01-01")
                validate_recheck_history(ROOT, row, item)

    def test_waiting_period_and_training_boundary(self):
        items = {i["id"]: i["body"] for i in validate_runtime()["items"]}
        for key in ("TW-19-017", "TW-07-013"):
            for phrase in ("14日", "第15日", "2026年12月2日", "2027年1月1日", "7日", "第8日"):
                self.assertIn(phrase, items[key])
        self.assertIn("不得與失業給付同時", items["TW-07-013"])
        self.assertIn("15日內返還", items["TW-19-017"])


if __name__ == "__main__":
    unittest.main()
