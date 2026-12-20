"""失眠指引來源更新及歷史保全。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class SleepSourceRecheckTests(unittest.TestCase):
    def test_reader_sources_and_history(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        register = json.loads((ROOT / "localization/retroactive-review-register-20261019.json").read_text())
        sources = {s["id"]: s for s in runtime["sources"]}
        for key in ("TW-03-008", "TW-03-026"):
            with self.subTest(id=key):
                item = next(i for i in runtime["items"] if i["id"] == key)
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                record = next(r for r in reversed(register["substantive_rechecks"]) if r["id"] == key)
                self.assertIn("sleep_cbt", sources)
                self.assertNotIn("sleep_cbt", item["source_ids"])
                self.assertNotIn(sources["sleep_cbt"]["url"], item["body"])
                self.assertIn(sources["prev_annan"]["url"], item["body"])
                self.assertEqual(record["after_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
                self.assertEqual(record["source_checks"], review["source_checks"])
                self.assertEqual(record["before_sha256"], review["before_sha256"])
                self.assertEqual((ROOT / item["target_path"]).read_text(), item["body"])
                self.assertFalse(review["professional_review"]["obtained"])
