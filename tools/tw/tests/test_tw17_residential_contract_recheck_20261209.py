"""Hash-bound review of residential long-term-care contracts and subsidy dates."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import git_history

import retroactive_audit as audit
from ci_language_policy import audit_drafts
from review_contract import validate_runtime

BASE = "65a8ea971cb94143369932c963b27d244f9d738b"
DATE = "2026-12-09"
DUE = "2026-12-17"
ITEM_ID = "TW-17-011"
ARTICLE = "locales/zh-TW/book/ch17/TW-17-011.md"
REVIEW = "localization/reviews/TW-17-011.json"
BATCH = "localization/tw17-residential-subsidy-contract-recheck-20261209.json"
BUNDLE = "localization/tw-edition/sources/tw17-residential-subsidy-contract-recheck-20261209.json"
REGISTER = "localization/retroactive-review-register-20261019.json"
SOURCE_ID = "follow_ltc_law"
NEW_SOURCE_ID = "ch17_ltc_law_contract_rights"


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def digest_json(value):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return digest(payload)


class ResidentialContractRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.item = cls.items[ITEM_ID]
        cls.manifest = read_json("localization/manifest.json")
        cls.manifest_item = next(row for row in cls.manifest["entries"] if row["id"] == ITEM_ID)
        cls.review = read_json(REVIEW)
        cls.batch = read_json(BATCH)
        cls.record = cls.batch["items"][0]
        cls.bundle = read_json(BUNDLE)
        cls.register = read_json(REGISTER)
        cls.history = cls.register["substantive_rechecks"]
        cls.history_record = next(
            row for row in cls.history
            if row["id"] == ITEM_ID and row.get("reviewed_at") == DATE
        )
        cls.base_runtime = json.loads(git_bytes(BASE, "localization/tw-edition/runtime.json"))
        cls.base_item = next(row for row in cls.base_runtime["items"] if row["id"] == ITEM_ID)
        cls.base_review = git_bytes(BASE, REVIEW)
        cls.base_register = json.loads(git_bytes(BASE, REGISTER))
        cls.base_sources = {row["id"]: row for row in cls.base_runtime["sources"]}
        cls.base_coverage = json.loads(git_bytes(BASE, "localization/tw-edition/coverage.json"))
        cls.article = (ROOT / ARTICLE).read_text(encoding="utf-8")
        cls.coverage = read_json("localization/tw-edition/coverage.json")

    def test_hashes_sources_and_append_only_history_match(self):
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual((self.batch["reviewed_at"], self.batch["review_due_at"]), (DATE, DUE))
        self.assertEqual(self.item["body"], self.article)
        body_sha = digest(self.article.encode("utf-8"))
        self.assertEqual(body_sha, self.review["target_sha256"])
        self.assertEqual(body_sha, self.review["source_reviewed_sha256"])
        self.assertEqual(self.history_record["after_sha256"], self.record["after_sha256"])
        latest = [row for row in self.history if row["id"] == ITEM_ID][-1]
        self.assertEqual(latest["before_sha256"], self.record["after_sha256"])
        self.assertEqual(body_sha, latest["after_sha256"])
        self.assertEqual(self.history_record["before_sha256"], digest(self.base_item["body"].encode("utf-8")))
        self.assertEqual(self.history_record["before_sha256"], self.record["before_sha256"])
        self.assertEqual(self.history_record["previous_body"], self.base_item["body"])
        self.assertEqual(self.history_record["prior_review_sha256"], digest(self.base_review))
        self.assertEqual(self.review["prior_review_sha256"], latest["prior_review_sha256"])
        self.assertEqual(latest["previous_source_ids"], self.history_record["source_ids"])
        self.assertEqual(self.item["source_ids"], self.manifest_item["sources"])
        self.assertEqual(self.item["source_ids"], self.review["source_ids"])
        self.assertEqual(self.record["reviewed_at"], DATE)
        self.assertEqual(self.record["review_due_at"], DUE)
        self.assertEqual(self.item["reviewed_at"], latest["reviewed_at"])
        self.assertEqual(self.item["review_due_at"], latest["review_due_at"])
        self.assertEqual(self.manifest_item["verified_at"], self.item["reviewed_at"])
        self.assertEqual(self.manifest_item["status"], "verified")
        self.assertEqual(self.history_record, self.record)

        previous_rows = self.base_register["substantive_rechecks"]
        self.assertEqual(self.history[:len(previous_rows)], previous_rows)
        appended = self.history[len(previous_rows):]
        # The saved batch snapshot includes the preceding TW-20-005 review and
        # this article's review. Later substantive rechecks are append-only and
        # must not make this historical batch expect an exact live suffix.
        self.assertEqual([row["id"] for row in appended[:2]], ["TW-20-005", ITEM_ID])
        self.assertIn(self.history_record, appended)
        audit.validate_recheck_history(ROOT, latest, self.item)

        self.assertEqual(
            {check["url"] for check in self.review["source_checks"]},
            {self.sources[key]["url"] for key in self.item["source_ids"]},
        )
        self.assertEqual(
            {check["url"] for check in self.record["source_checks"]},
            {self.sources[key]["url"] for key in self.record["source_ids"]},
        )

    def test_2026_subsidy_deadline_and_contract_scope_are_explicit(self):
        for phrase in (
            "先打119求援",
            "2026年12月16日",
            "2026年度實際入住情形追溯認列",
            "逾期後請向1966或受理縣市確認",
            "不要沿用本年度期限",
            "最高每月補助新臺幣1萬5,000元",
            "僅依此資格申請者，每月最高5,000元",
            "仍須逐案取得申請人的申請意思",
            "不能把這個範圍套到護理之家、老人福利機構",
            "7個工作日內",
        ):
            self.assertIn(phrase, self.article)
        self.assertNotIn("本次審查", self.article)
        self.assertNotIn("AI輔助", self.article)
        self.assertNotIn("先119及立即醫療處理", self.article)
        self.assertTrue(self.review["professional_review"]["required"])
        self.assertFalse(self.review["professional_review"]["obtained"])
        self.assertEqual(self.review["professional_review"]["status"], "pending")
        statistic = self.review["statistics_assessed"][0]
        self.assertEqual(statistic["kind"], "frequency_not_estimated")
        self.assertIsNone(statistic["numerator"])
        self.assertIsNone(statistic["denominator"])
        self.assertIn("不計算發生率、盛行率或個人機率", statistic["limitations"])

    def test_law_source_scope_is_split_without_mutating_shared_history(self):
        current_source = self.sources[NEW_SOURCE_ID]
        prior_source = self.base_sources[SOURCE_ID]
        self.assertEqual(self.batch["new_source_ids"], [NEW_SOURCE_ID])
        self.assertEqual(self.record["new_source_ids"], [NEW_SOURCE_ID])
        self.assertEqual(self.batch["updated_source_ids"], [])
        self.assertEqual(self.record["updated_source_ids"], [])
        self.assertEqual(self.sources[SOURCE_ID], prior_source)
        self.assertEqual(
            self.record["retired_sources"][0]["prior_source_sha256"],
            digest_json(prior_source),
        )
        self.assertEqual(self.record["retired_sources"][0]["replacement_ids"], [NEW_SOURCE_ID])
        self.assertEqual(
            self.bundle["sources"],
            [[NEW_SOURCE_ID, current_source["title"], current_source["url"], current_source["supports"]]],
        )
        self.assertIn("3、35、39、42、45條", current_source["title"])
        self.assertIn("收費項目及金額應報所在地主管機關核定", current_source["supports"])
        self.assertIn("陳情、申訴及調處", current_source["supports"])

    def test_bundle_counts_and_live_coverage_match(self):
        prior_batch = read_json("localization/ch20-formula-temperature-recheck-20261208.json")
        for field in (
            "core_reviewed_entries", "runtime_items", "runtime_sources", "source_registry",
            "json_files_checked", "substantive_rechecks", "publication_ready",
            "unresolved_reference_occurrences", "unresolved_source_id_kinds",
        ):
            self.assertEqual(self.batch["counts_before"][field], prior_batch["counts_after"][field])
        self.assertEqual(self.batch["source_bundle_path"], BUNDLE)
        bundle_sha = digest((ROOT / BUNDLE).read_bytes())
        self.assertEqual(bundle_sha, self.batch["source_bundle_sha256"])
        self.assertEqual(bundle_sha, self.record["source_bundle_sha256"])
        self.assertEqual(git_history.rewritten_revision(self.bundle["baseline_main_sha"]), BASE)
        self.assertEqual(self.bundle["checked_at"], DATE)
        self.assertEqual({row[0] for row in self.bundle["sources"]}, {NEW_SOURCE_ID})
        self.assertEqual(self.bundle["updated_sources"], [])
        self.assertEqual(self.coverage, audit_drafts())

        before = self.batch["counts_before"]
        after = self.batch["counts_after"]
        self.assertEqual(after["json_files_checked"], before["json_files_checked"] + 2)
        self.assertEqual(after["source_registry"], before["source_registry"] + 1)
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + 1)
        self.assertEqual(after["core_completed"], before["core_completed"])
        self.assertEqual(after["substantive_rechecks"], before["substantive_rechecks"] + 1)
        # Historical batch counts are a snapshot; later source bundles add JSON
        # files, so current coverage may legitimately be greater.
        self.assertGreaterEqual(
            self.coverage["json_files_checked"], after["json_files_checked"]
        )
        self.assertGreaterEqual(len(self.runtime["sources"]), after["runtime_sources"])
        self.assertGreaterEqual(self.coverage["registry_sources"], after["source_registry"])
        self.assertGreaterEqual(self.coverage["publication_completed_entries"], after["core_completed"])
        # The snapshot must be represented in the live append-only history;
        # later reviews may make the current history longer than the snapshot.
        self.assertGreaterEqual(len(self.history), after["substantive_rechecks"])
        self.assertFalse(after["publication_ready"])
        self.assertFalse(self.coverage["publication_ready"])


if __name__ == "__main__":
    unittest.main()
