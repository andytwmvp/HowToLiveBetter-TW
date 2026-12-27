"""核對核子事故與地震受困指引的來源、歷史及求援界線。"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit
from review_contract import validate_runtime


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class DisasterResponseTests(unittest.TestCase):
    def test_review_and_reader_boundaries(self):
        runtime = validate_runtime(ROOT)
        item = next(i for i in runtime["items"] if i["id"] == "TW-NAV-010")
        review = read("localization/reviews/TW-NAV-010.json")
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        row = next(r for r in reversed(rows) if r["id"] == item["id"])
        audit.validate_recheck_history(ROOT, row, item)
        self.assertEqual(review["target_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
        self.assertEqual(review["source_bundle_sha256"],
                         hashlib.sha256((ROOT / review["source_bundle_path"]).read_bytes()).hexdigest())
        self.assertFalse(review["professional_review"]["obtained"])
        for phrase in ("核子事故警報", "室內循環", "不要自行服用", "119", "規律敲擊", "不穩定的瓦礫"):
            self.assertIn(phrase, item["body"])
        self.assertEqual({c["url"] for c in review["source_checks"]},
                         {s["url"] for s in runtime["sources"] if s["id"] in item["source_ids"]})
