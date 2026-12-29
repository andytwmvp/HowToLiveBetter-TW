"""嚴重過敏、抽搐及哽塞再審的來源與安全分流。"""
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
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class SeizureAllergyChokingRecheckTests(unittest.TestCase):
    def test_evidence_and_history(self):
        runtime = validate_runtime()
        items = {i["id"]: i for i in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        entries = {e["id"]: e for e in read("localization/manifest.json")["entries"]}
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in ("TW-13-015", "TW-13-016", "TW-13-026"):
            with self.subTest(key=key):
                item = items[key]
                row = next(r for r in reversed(rows) if r["id"] == key)
                review = read(f"localization/reviews/{key}.json")
                body = (ROOT / item["target_path"]).read_bytes()
                digest = hashlib.sha256(body).hexdigest()
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(digest, row["after_sha256"])
                self.assertEqual(digest, review["target_sha256"])
                self.assertEqual(item["source_ids"], entries[key]["sources"])
                urls = {sources[s]["url"] for s in item["source_ids"]}
                self.assertEqual(urls, {c["url"] for c in review["source_checks"]})
                self.assertEqual(urls, set(re.findall(r"\]\((https?://[^)]+)\)", item["body"])))
                self.assertFalse(review["professional_review"]["obtained"])
                validate_recheck_history(ROOT, row, item)

    def test_safety_actions(self):
        bodies = {i["id"]: i["body"] for i in validate_runtime()["items"]}
        for key, phrases in {
            "TW-13-015": ("若症狀未改善或再發", "第二支本人處方", "仍須送急診"),
            "TW-13-016": ("持續達五分鐘", "首次發作", "也立即撥119", "不要強行壓制"),
            "TW-13-026": ("懷孕後期或無法環抱腹部者改用胸部推擠", "開始CPR"),
        }.items():
            for phrase in phrases:
                self.assertIn(phrase, bodies[key], key)


if __name__ == "__main__":
    unittest.main()
