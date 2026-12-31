"""勞退申報、保險與未成年人交易的再審契約。"""
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[3]
PHRASES = {
    "TW-05-020": ("2026年8月1日", "逕向勞保局", "繼續適用舊制", "60歲", "急用金"),
    "TW-05-025": ("健保", "除外責任", "書面詢問", "解約金"),
    "TW-05-040": ("照顧者", "收入", "受益人", "疾病"),
    "TW-05-009": ("未滿7歲", "未滿18歲", "法定代理人", "詐術", "2023年1月1日"),
}


class RetirementHouseholdTests(unittest.TestCase):
    def test_reader_and_history(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        register = json.loads((ROOT / "localization/retroactive-review-register-20261019.json").read_text())
        items = {i["id"]: i for i in runtime["items"]}
        for key, phrases in PHRASES.items():
            with self.subTest(id=key):
                record = next(r for r in reversed(register["substantive_rechecks"]) if r["id"] == key)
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

    def test_retirement_effective_dates(self):
        review = json.loads((ROOT / "localization/reviews/TW-05-020.json").read_text())
        self.assertEqual([(x["published_at"], x["effective_at"]) for x in review["legal_temporal_checks"]],
                         [("2026-03-25", "2026-08-01"), ("2026-07-15", "2026-07-17")])
