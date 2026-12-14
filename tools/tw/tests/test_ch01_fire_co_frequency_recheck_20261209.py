"""第1章住宅火災與一氧化碳統計更新之版本、來源及限制驗證。"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
import retroactive_audit as audit
from review_contract import ROOT, validate_runtime


BASE = "415f00410d061095203cf64c2273ccd2a65c20c8"
ITEM_ID = "TW-01-003"
SOURCE_ID = "ch01_nfa_co_latest_20261120"
REVIEWED_AT = "2026-12-09"
REVIEW_DUE_AT = "2027-03-09"


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class Chapter01FireCoFrequencyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.item = next(row for row in cls.runtime["items"] if row["id"] == ITEM_ID)
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.manifest_entry = next(
            row for row in load_json("localization/manifest.json")["entries"]
            if row["id"] == ITEM_ID
        )
        cls.review = load_json(f"localization/reviews/{ITEM_ID}.json")
        cls.register = load_json("localization/retroactive-review-register-20261019.json")
        cls.rows = [
            row for row in cls.register["substantive_rechecks"]
            if row["id"] == ITEM_ID and row.get("reviewed_at") == REVIEWED_AT
        ]
        cls.record = cls.rows[0] if len(cls.rows) == 1 else {}

    def test_formal_body_sources_review_and_history_are_synchronized(self):
        raw = (ROOT / self.manifest_entry["target_path"]).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        self.assertEqual(raw.decode("utf-8"), self.item["body"])
        self.assertEqual(digest, self.review["target_sha256"])
        self.assertEqual(digest, self.review["source_reviewed_sha256"])
        self.assertEqual(self.manifest_entry["sources"], self.item["source_ids"])
        self.assertEqual(self.item["source_ids"], self.record["source_ids"])
        self.assertEqual(self.review["source_ids"], self.item["source_ids"])
        self.assertIn(SOURCE_ID, self.item["source_ids"])
        self.assertEqual(self.manifest_entry["verified_at"], REVIEWED_AT)
        self.assertEqual(self.item["reviewed_at"], REVIEWED_AT)
        self.assertEqual(self.review["reviewed_at"], REVIEWED_AT)
        self.assertEqual(self.item["review_due_at"], REVIEW_DUE_AT)
        self.assertEqual(self.review["review_due_at"], REVIEW_DUE_AT)
        self.assertEqual(self.record["review_due_at"], REVIEW_DUE_AT)
        self.assertEqual(self.review["source_checks"], self.record["source_checks"])
        self.assertEqual(self.review["limits"], self.record["limits"])
        self.assertEqual(
            {check["url"] for check in self.review["source_checks"]},
            {self.sources[source_id]["url"] for source_id in self.item["source_ids"]},
        )
        source_check = next(
            check for check in self.review["source_checks"]
            if check.get("source_id") == SOURCE_ID
        )
        self.assertEqual(source_check["accessed_at"], REVIEWED_AT)
        self.assertEqual(
            self.record["review_sha256"],
            hashlib.sha256((ROOT / f"localization/reviews/{ITEM_ID}.json").read_bytes()).hexdigest(),
        )
        self.assertEqual(self.record["status"], "ai_source_rechecked_professional_pending")
        self.assertTrue(self.record["professional_review"]["required"])
        self.assertFalse(self.record["professional_review"]["obtained"])

        old_runtime = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/runtime.json"],
            cwd=ROOT, text=True,
        ))
        old_item = next(row for row in old_runtime["items"] if row["id"] == ITEM_ID)
        self.assertEqual(
            self.record["before_sha256"],
            hashlib.sha256(old_item["body"].encode("utf-8")).hexdigest(),
        )
        old_review = subprocess.check_output(
            ["git", "show", f"{BASE}:localization/reviews/{ITEM_ID}.json"], cwd=ROOT
        )
        self.assertEqual(git_history.rewritten_revision(self.record["prior_revision"]), BASE)
        self.assertEqual(self.record["prior_review_sha256"], hashlib.sha256(old_review).hexdigest())

        old_register = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/retroactive-review-register-20261019.json"],
            cwd=ROOT, text=True,
        ))
        old_rows = old_register["substantive_rechecks"]
        self.assertEqual(self.register["substantive_rechecks"][:len(old_rows)], old_rows)
        self.assertIn(self.record, self.register["substantive_rechecks"][len(old_rows):])
        audit.validate_recheck_history(ROOT, self.record, self.item)

    def test_current_co_statistics_have_explicit_scope_and_denominator_limits(self):
        body = self.item["body"]
        self.assertLess(body.index("## 適用情境與第一步"), body.index("## 臺灣實作與下一步"))
        self.assertLess(body.index("## 臺灣實作與下一步"), body.index("臺灣發生頻率與統計定義"))
        for claim in ("2026年1月1日至11月19日", "12起事故", "1人死亡", "48人送醫", "10起", "沒有住宅戶數、設備數或暴露時間分母"):
            self.assertIn(claim, body)
        co_stat = next(
            row for row in self.record["statistics_assessed"]
            if row["indicator"] == "一氧化碳中毒事故及傷亡人數"
        )
        self.assertEqual(co_stat["period"], "2026-01-01至2026-11-19")
        self.assertEqual(co_stat["scope"], "臺灣全國；未滿全年")
        self.assertIsNone(co_stat["denominator"])
        self.assertEqual(co_stat["numerator"]["incidents"], 12)
        self.assertEqual(co_stat["numerator"]["deaths"], 1)
        self.assertEqual(co_stat["numerator"]["sent_for_medical_care"], 48)
        self.assertEqual(co_stat["unit"]["sent_for_medical_care"], "人送醫")
        self.assertIn("不可換算個人發生率", co_stat["limitations"])
        self.assertEqual(co_stat["source_ids"], [SOURCE_ID])

        cause_stat = next(
            row for row in self.record["statistics_assessed"]
            if row["indicator"] == "12起一氧化碳事故中屋外式熱水器通風不足的原因分類"
        )
        self.assertEqual(cause_stat["numerator"], 10)
        self.assertEqual(cause_stat["denominator"], 12)
        self.assertEqual(cause_stat["unit"], "起事故")
        self.assertEqual(cause_stat["source_ids"], [SOURCE_ID])
        self.assertIn("不能換算個人發生率", cause_stat["limitations"])

        sibling = next(row for row in self.runtime["items"] if row["id"] == "TW-01-004")
        for claim in ("12件", "死亡1人", "送醫48人", "10件"):
            self.assertIn(claim, sibling["body"])

    def test_existing_source_was_reused_without_rewriting_its_provenance(self):
        self.assertEqual(self.record["new_source_ids"], [SOURCE_ID])
        self.assertEqual(self.record["source_records_reused"], [SOURCE_ID])
        self.assertEqual(self.record["updated_source_ids"], [])
        base_runtime = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/runtime.json"],
            cwd=ROOT, text=True,
        ))
        old_sources = {row["id"]: row for row in base_runtime["sources"]}
        self.assertIn(SOURCE_ID, old_sources)
        self.assertEqual(self.sources[SOURCE_ID], old_sources[SOURCE_ID])


if __name__ == "__main__":
    unittest.main()
