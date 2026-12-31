"""婚姻及子女權益再審的來源、期限與歷史契約。"""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PHRASES = {
    "TW-10-022": ("道德上義務", "六個月", "一年", "受益人"),
    "TW-10-015": ("法院調解或和解", "30天", "顯然過苛", "113"),
    "TW-10-023": ("最佳利益", "扶養未成年子女", "會面交往"),
    "TW-10-021": ("民國116年2月17日", "兄弟姊妹", "法定繼承順序"),
}


class MarriageChildrenRightsTests(unittest.TestCase):
    def test_review_history_and_reader_claims(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        history = json.loads((ROOT / "localization/retroactive-review-register-20261019.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        for key, phrases in PHRASES.items():
            with self.subTest(id=key):
                record = next(r for r in reversed(history["substantive_rechecks"]) if r["id"] == key)
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                previous = json.loads(subprocess.check_output(
                    ["git", "show", record["prior_revision"] + ":localization/tw-edition/runtime.json"], cwd=ROOT))
                old = next(i for i in previous["items"] if i["id"] == key)
                digest = lambda body: hashlib.sha256(body.encode()).hexdigest()
                self.assertEqual(digest(old["body"]), record["before_sha256"])
                self.assertEqual(digest(items[key]["body"]), record["after_sha256"])
                self.assertEqual(review["source_ids"], record["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                for phrase in phrases:
                    self.assertIn(phrase, items[key]["body"])

    def test_inheritance_effective_date(self):
        review = json.loads((ROOT / "localization/reviews/TW-10-021.json").read_text())
        dates = {r["source_id"]: (r["published_at"], r["effective_at"]) for r in review["legal_temporal_checks"]}
        self.assertEqual(dates["civil_1223_20261231"], ("2026-08-17", "2027-02-17"))
