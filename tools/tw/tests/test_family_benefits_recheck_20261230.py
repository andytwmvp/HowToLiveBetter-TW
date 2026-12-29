"""生育權益再審的日期、統計與來源界線。"""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
IDS = ("TW-18-001", "TW-18-002", "TW-18-003", "TW-18-007")


class FamilyBenefitsRecheckTests(unittest.TestCase):
    def test_evidence_and_reader_boundaries(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        history = json.loads((ROOT / "localization/retroactive-review-register-20261019.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        phrases = {
            IDS[0]: ("系統轉送審查", "滿2歲當月不可重複領取", "22.5萬元"),
            IDS[1]: ("2027年1月1日施行", "10日前", "國籍或配偶身分", "280日", "181日"),
            IDS[2]: ("不得因懷孕", "勞動局", "協助申訴"),
            IDS[3]: ("51,221", "23.5%", "17.7%", "不能當成自然受孕率", "分別計算"),
        }
        for key in IDS:
            with self.subTest(id=key):
                item = items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                record = next(r for r in reversed(history["substantive_rechecks"])
                              if r["id"] == key and r["reviewed_at"] == "2026-12-30")
                previous = json.loads(subprocess.check_output(
                    ["git", "show", record["prior_revision"] + ":localization/tw-edition/runtime.json"],
                    cwd=ROOT))
                old = next(i for i in previous["items"] if i["id"] == key)
                self.assertEqual(hashlib.sha256(old["body"].encode()).hexdigest(), record["before_sha256"])
                self.assertEqual(hashlib.sha256(item["body"].encode()).hexdigest(), record["after_sha256"])
                self.assertEqual(review["source_ids"], record["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                for phrase in phrases[key]:
                    self.assertIn(phrase, item["body"])
        stat = items[IDS[3]]
        review = json.loads((ROOT / f"localization/reviews/{stat['id']}.json").read_text())
        self.assertEqual(review["statistics_assessed"][0]["denominator"], "51,221個治療週期")
