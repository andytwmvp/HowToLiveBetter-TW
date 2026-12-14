"""逐題保留臺灣相關的長者照護預付款與投資風險內容。"""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import git_history

from ci_language_policy import audit_drafts
from retroactive_audit import validate_recheck_history
from review_contract import publication_report, validate_runtime

BASE = "2e50fbf9058faca2bf827e1d2d164ee21e081d05"
ITEM_ID = "TW-17-005"
BODY_PATH = "locales/zh-TW/book/ch17/TW-17-005.md"
REVIEW_PATH = f"localization/reviews/{ITEM_ID}.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
BATCH_PATH = "localization/topic-fidelity-eldercare-prepayment-20261114.json"
SOURCE_PATH = "localization/tw-edition/sources/topic-fidelity-eldercare-prepayment-20261114.json"
SOURCE_ID = "ch17_fake_eldercare_project_investment_20260315"
SOURCE_URL = "https://www.pbs.npa.gov.tw/ch/app/data/view?id=18740&module=wg183&serno=4b8d83e5-53dd-4382-b927-a01d5793eb05"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class EldercareTopicFidelityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.item = next(x for x in cls.runtime["items"] if x["id"] == ITEM_ID)
        cls.sources = {x["id"]: x for x in cls.runtime["sources"]}
        cls.manifest = next(x for x in read("localization/manifest.json")["entries"] if x["id"] == ITEM_ID)
        cls.review = read(REVIEW_PATH)
        cls.register = read(REGISTER_PATH)
        cls.record = next(
            x for x in reversed(cls.register["substantive_rechecks"])
            if x["id"] == ITEM_ID and x["reviewed_at"] == "2026-11-14"
        )
        cls.batch = read(BATCH_PATH)

    def test_recheck_is_append_only_and_hash_bound(self):
        old_body = git_bytes(BASE, BODY_PATH)
        old_review = git_bytes(BASE, REVIEW_PATH)
        body = (ROOT / BODY_PATH).read_bytes()

        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(git_history.rewritten_revision(self.record["prior_revision"]), BASE)
        self.assertEqual(self.record["before_sha256"], sha(old_body))
        self.assertEqual(self.record["previous_body"].encode("utf-8"), old_body)
        self.assertEqual(self.record["prior_review_sha256"], sha(old_review))
        self.assertNotEqual(self.record["before_sha256"], self.record["after_sha256"])
        body_sha = sha(body)
        self.assertEqual(self.review["target_sha256"], body_sha)
        copy_cleanup = next(
            (row for row in reversed(self.register["reader_copy_cleanups"])
             if row.get("id") == ITEM_ID and row.get("after_sha256") == body_sha),
            None,
        )
        if copy_cleanup:
            self.assertEqual(copy_cleanup["before_sha256"], self.record["after_sha256"])
            self.assertEqual(self.review["source_reviewed_sha256"], self.record["after_sha256"])
            self.assertEqual(self.review["reader_copy_cleanup"]["after_sha256"], body_sha)
        else:
            self.assertEqual(self.record["after_sha256"], body_sha)
            self.assertEqual(self.review["source_reviewed_sha256"], body_sha)
        self.assertEqual(self.manifest["verified_at"], self.review["reviewed_at"])
        self.assertEqual(self.manifest["sources"], self.item["source_ids"])
        self.assertEqual(self.review["source_ids"], self.item["source_ids"])
        self.assertEqual(self.review["source_checks"], self.record["source_checks"])
        self.assertEqual(self.review["limits"], self.record["limits"])
        if copy_cleanup:
            self.assertEqual(copy_cleanup["prior_review_sha256"], self.batch["items"][0]["review_sha256"])
        else:
            self.assertEqual(self.batch["items"][0]["review_sha256"], sha((ROOT / REVIEW_PATH).read_bytes()))
        self.assertFalse(self.review["professional_review"]["obtained"])
        validate_recheck_history(ROOT, self.record, self.item)

    def test_taiwan_case_is_bounded_and_not_used_as_a_rate(self):
        body = self.item["body"]
        topic = self.review["topic_fidelity_review"]
        case = self.review["statistics_assessed"][0]

        self.assertEqual(topic["decision"], "retain_localized_core_with_scoped_taiwan_case")
        self.assertIn("和付費購買住宿服務是不同交易", body)
        self.assertIn("單一假投資案例", body)
        self.assertIn("不能推算個人受騙機率", body)
        self.assertIn("報導沒有說明當事人年齡", case["limitations"])
        self.assertEqual(case["value"]["reported_cases"], 1)
        self.assertIsNone(case["denominator"])
        self.assertIsNone(self.review["statistics_assessed"][1]["value"])
        self.assertIsNone(self.review["statistics_assessed"][1]["denominator"])

    def test_china_only_legal_claims_are_not_restored(self):
        body = self.item["body"]
        topic = self.review["topic_fidelity_review"]

        self.assertIn("《銀行法》第5-1條", body)
        self.assertIn("不是每項預付款、服務契約或投資約定都違法", body)
        self.assertIn("不恢復中國法條", topic["reader_content_decision"])
        self.assertNotIn("防範和處置非法集資條例", body)
        self.assertIn("不能用其案件數推估臺灣發生率", topic["reason"])

    def test_sources_and_runtime_exports_match(self):
        body = self.item["body"]
        body_urls = set(re.findall(r"\]\((https://[^)]+)\)", body))
        runtime_urls = {self.sources[key]["url"] for key in self.item["source_ids"]}
        review_urls = {x["url"] for x in self.review["source_checks"]}
        new_source = self.sources[SOURCE_ID]
        ledger = read(SOURCE_PATH)["sources"]

        self.assertLessEqual(body_urls, runtime_urls)
        self.assertEqual(runtime_urls, review_urls)
        self.assertEqual(new_source["url"], SOURCE_URL)
        self.assertEqual(new_source["published_at"], "2026-03-15")
        self.assertIn(SOURCE_ID, self.batch["new_source_ids"])
        self.assertEqual(ledger[0][0], SOURCE_ID)
        self.assertIn("未說明該女子年齡", new_source["supports"])

    def test_counts_reflect_live_data_without_claiming_publication_ready(self):
        counts = self.batch["counts_after"]
        baseline_coverage = json.loads(git_bytes(BASE, "localization/tw-edition/coverage.json"))
        baseline_runtime = json.loads(git_bytes(BASE, "localization/tw-edition/runtime.json"))
        baseline_register = json.loads(git_bytes(BASE, REGISTER_PATH))
        baseline_manifest = json.loads(git_bytes(BASE, "localization/manifest.json"))
        before = self.batch["counts_before"]

        self.assertEqual(before["manifest_entries"], len(baseline_manifest["entries"]))
        self.assertEqual(before["verified_core_entries"], baseline_coverage["core_reviewed_entries"])
        self.assertEqual(before["runtime_items"], len(baseline_runtime["items"]))
        self.assertEqual(before["runtime_sources"], len(baseline_runtime["sources"]))
        self.assertEqual(before["source_registry"], baseline_coverage["registry_sources"])
        self.assertEqual(before["review_rechecks"], len(baseline_register["substantive_rechecks"]))
        self.assertEqual(before["coverage_json_files"], baseline_coverage["json_files_checked"])
        self.assertEqual(before["unresolved_source_ids"], len(baseline_coverage["unresolved_source_ids"]))
        self.assertEqual(
            before["unresolved_reference_occurrences"],
            baseline_coverage["unresolved_reference_occurrences"],
        )
        self.assertEqual(before["publication_completed_entries"], baseline_coverage["publication_completed_entries"])
        self.assertEqual(before["publication_ready"], baseline_coverage["publication_ready"])

        self.assertEqual(counts["manifest_entries"], before["manifest_entries"])
        self.assertEqual(counts["verified_core_entries"], before["verified_core_entries"])
        self.assertEqual(counts["runtime_items"], before["runtime_items"])
        self.assertEqual(counts["runtime_sources"], before["runtime_sources"] + len(self.batch["new_source_ids"]))
        self.assertEqual(counts["source_registry"], before["source_registry"] + len(self.batch["new_source_ids"]))
        self.assertEqual(counts["review_rechecks"], before["review_rechecks"] + 1)
        self.assertEqual(counts["coverage_json_files"], before["coverage_json_files"] + 2)
        self.assertEqual(counts["unresolved_source_ids"], before["unresolved_source_ids"])
        self.assertEqual(counts["unresolved_reference_occurrences"], before["unresolved_reference_occurrences"])
        self.assertEqual(counts["publication_completed_entries"], before["publication_completed_entries"])
        self.assertFalse(counts["publication_ready"])

        # This test preserves the historical PR snapshot while allowing later batches to advance live totals.
        audit = audit_drafts()
        live_coverage = read("localization/tw-edition/coverage.json")
        publication = publication_report()
        self.assertGreaterEqual(len(self.runtime["sources"]), counts["runtime_sources"])
        self.assertGreaterEqual(len(self.register["substantive_rechecks"]), counts["review_rechecks"])
        self.assertGreaterEqual(live_coverage["registry_sources"], counts["source_registry"])
        self.assertGreaterEqual(live_coverage["json_files_checked"], counts["coverage_json_files"])
        self.assertEqual(live_coverage["registry_sources"], audit["registry_sources"])
        self.assertEqual(live_coverage["json_files_checked"], audit["json_files_checked"])
        self.assertEqual(live_coverage["publication_ready"], publication["publication_ready"])


if __name__ == "__main__":
    unittest.main()
