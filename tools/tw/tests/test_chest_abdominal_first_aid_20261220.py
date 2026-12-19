"""胸腹傷口分流及回溯證據一致性。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class ChestAbdominalFirstAidTests(unittest.TestCase):
    def test_reader_and_review_contract(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        register = json.loads((ROOT / "localization/retroactive-review-register-20261019.json").read_text())
        for key in ("TW-13-012", "TW-13-040"):
            with self.subTest(id=key):
                item = next(i for i in runtime["items"] if i["id"] == key)
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                record = next(r for r in reversed(register["substantive_rechecks"]) if r["id"] == key)
                body = item["body"]
                self.assertIn("119", body)
                self.assertIn("不要", body)
                self.assertIn("內臟外露", body)
                self.assertIn("firstaid_ifrc_2025_chest_abdomen", item["source_ids"])
                self.assertEqual((ROOT / item["target_path"]).read_text(), body)
                self.assertEqual(record["after_sha256"], hashlib.sha256(body.encode()).hexdigest())
                self.assertEqual(record["source_checks"], review["source_checks"])
                self.assertFalse(record["professional_review"]["obtained"])

    def test_distinct_wound_boundaries(self):
        body = (ROOT / "locales/zh-TW/book/ch13/TW-13-012.md").read_text()
        self.assertIn("避免完全封住傷口", body)
        self.assertIn("不要壓在外露組織上或推回體內", body)
        self.assertIn("胸腹傷口都不可使用止血帶", body)
