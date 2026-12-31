"""婚姻統計、健康研究與安全求助的再審契約。"""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PHRASES = {
    "TW-10-007": ("104,376對", "52,140對", "8.4年", "不同結婚世代"),
    "TW-10-008": ("95篇", "從未結婚", "無法證明", "110"),
    "TW-10-017": ("42對", "實驗傷口", "113", "暴力"),
    "TW-10-019": ("六個月", "法院", "性傾向", "113"),
    "TW-10-020": ("個別", "保密", "113", "諮商"),
}


class RelationshipEvidenceTests(unittest.TestCase):
    def test_reader_and_review_evidence(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        history = json.loads((ROOT / "localization/retroactive-review-register-20261019.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        for key, phrases in PHRASES.items():
            with self.subTest(id=key):
                record = next(r for r in reversed(history["substantive_rechecks"]) if r["id"] == key)
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                prior = json.loads(subprocess.check_output(
                    ["git", "show", record["prior_revision"] + ":localization/tw-edition/runtime.json"], cwd=ROOT))
                old = next(i for i in prior["items"] if i["id"] == key)
                self.assertEqual(hashlib.sha256(old["body"].encode()).hexdigest(), record["before_sha256"])
                self.assertEqual(hashlib.sha256(items[key]["body"].encode()).hexdigest(), record["after_sha256"])
                self.assertEqual(review["source_ids"], record["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                for phrase in phrases:
                    self.assertIn(phrase, items[key]["body"])

    def test_statistics_are_scoped(self):
        review = json.loads((ROOT / "localization/reviews/TW-10-007.json").read_text())
        self.assertEqual([s["value"] for s in review["statistics_assessed"]], [104376, 52140])
        self.assertTrue(all(s["denominator"] and s["limitations"] for s in review["statistics_assessed"]))
