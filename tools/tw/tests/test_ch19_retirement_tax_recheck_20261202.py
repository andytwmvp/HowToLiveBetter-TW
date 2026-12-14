"""第19章116年度退職所得公告更新與歷史證據回歸。"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from ci_language_policy import audit_drafts
from review_contract import ROOT, publication_report, validate_runtime

BASE = "7e6443c4a3fda289c48bf13bf3978a3e56130ac4"
ITEM_ID = "TW-19-018"
BODY_PATH = "locales/zh-TW/book/ch19/TW-19-018.md"
REVIEW_PATH = "localization/reviews/TW-19-018.json"
BUNDLE_PATH = "localization/tw-edition/sources/ch19-retirement-tax-recheck-20261202.json"
BATCH_PATH = "localization/ch19-retirement-tax-recheck-20261202.json"
NEW_SOURCE_IDS = {
    "ch19_tax_116_gazette_20261201",
    "ch19_tax_116_mof_notice_20261201",
    "ch19_income_tax_act_article14_20261202",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_json(path):
    raw = subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)
    return json.loads(raw)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class RetirementTaxRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = read_json("localization/manifest.json")
        cls.entry = next(e for e in cls.manifest["entries"] if e["id"] == ITEM_ID)
        cls.runtime = validate_runtime()
        cls.item = next(e for e in cls.runtime["items"] if e["id"] == ITEM_ID)
        cls.review = read_json(REVIEW_PATH)
        cls.bundle = read_json(BUNDLE_PATH)
        cls.batch = read_json(BATCH_PATH)
        cls.register = read_json("localization/retroactive-review-register-20261019.json")
        cls.coverage = read_json("localization/tw-edition/coverage.json")
        cls.body = (ROOT / BODY_PATH).read_text(encoding="utf-8")
        cls.base_runtime = git_json("localization/tw-edition/runtime.json")
        cls.base_review_raw = subprocess.check_output(
            ["git", "show", f"{BASE}:{REVIEW_PATH}"], cwd=ROOT
        )
        cls.base_register = git_json("localization/retroactive-review-register-20261019.json")
        cls.base_coverage = git_json("localization/tw-edition/coverage.json")
        cls.record = next(
            r for r in cls.register["substantive_rechecks"]
            if r["id"] == ITEM_ID and r["reviewed_at"] == "2026-12-02"
        )

    def test_article_manifest_runtime_review_and_source_links_match(self):
        body_sha = digest(self.body.encode("utf-8"))
        self.assertEqual(self.item["body"], self.body)
        self.assertEqual(self.item["source_ids"], self.entry["sources"])
        self.assertEqual(self.entry["status"], "verified")
        self.assertEqual(self.entry["verified_at"], "2026-12-02")
        self.assertEqual(self.review["target_sha256"], body_sha)
        self.assertEqual(self.review["source_reviewed_sha256"], body_sha)
        self.assertEqual(self.review["reviewed_at"], self.item["reviewed_at"])
        self.assertEqual(self.review["review_due_at"], self.item["review_due_at"])
        self.assertEqual(self.record["after_sha256"], body_sha)
        self.assertEqual(self.record["source_checks"], self.review["source_checks"])
        source_urls = {
            s["id"]: s["url"] for s in self.runtime["sources"]
            if s["id"] in self.item["source_ids"]
        }
        self.assertEqual(set(source_urls), set(self.item["source_ids"]))
        body_urls = set(__import__("re").findall(r"\]\((https?://[^)]+)\)", self.body))
        self.assertEqual(body_urls, set(source_urls.values()))
        self.assertEqual({row["url"] for row in self.review["source_checks"]}, set(source_urls.values()))
        self.assertEqual({row["source_id"] for row in self.review["source_checks"]}, set(self.item["source_ids"]))
        self.assertEqual(self.item["review_status"], "source_checked")

    def test_116_year_thresholds_and_annual_timing_are_supported(self):
        for phrase in (
            "116年度", "2027年領取", "117年5月申報", "206,000元", "414,000元",
            "894,000元", "1.87%", "未達3%", "所得額為零", "191,000元不是稅額，而是退職所得的計算額"
        ):
            self.assertIn(phrase, self.body)
        self.assertNotIn("目前尚未公布116年度", self.body)
        self.assertNotIn("若在2027年領取，請先查看財政部最新公告", self.body)
        self.assertNotRegex(self.body, r"批次摘要|AI審查|尚待專業審閱|CI通過|PR\s*#\d+")
        self.assertEqual(618_000, 206_000 * 3)
        self.assertEqual(1_242_000, 414_000 * 3)
        self.assertEqual((1_000_000 - 618_000) / 2, 191_000)
        checks = {row["source_id"]: row for row in self.review["source_checks"]}
        self.assertIn("台財稅字第11504672280號", checks["ch19_tax_116_gazette_20261201"]["supporting_passage"])
        self.assertIn("1.87%", checks["ch19_tax_116_mof_notice_20261201"]["supporting_passage"])
        self.assertIn("未列116年度", checks["tax2026"]["supporting_passage"])
        self.assertIn("第14條第1項第9類", self.body)
        self.assertIn("尾數未滿6個月以半年計", self.body)
        self.assertIn("已在提繳年度計入薪資所得課稅", self.body)
        self.assertNotIn("本次未找到", self.body)
        self.assertIn("11500086671", checks["ch19_income_tax_act_article14_20261202"]["supporting_passage"])

    def test_new_source_bundle_matches_runtime_without_mutating_old_sources(self):
        old_sources = self.base_runtime["sources"]
        base_source_ids = {s["id"] for s in old_sources}
        current_source_ids = {s["id"] for s in self.runtime["sources"]}
        self.assertEqual(self.runtime["sources"][:len(old_sources)], old_sources)
        self.assertTrue(NEW_SOURCE_IDS.issubset(current_source_ids - base_source_ids))
        self.assertEqual(
            self.batch["counts_after_expected"]["runtime_sources"],
            len(old_sources) + len(NEW_SOURCE_IDS),
        )
        bundle_rows = {row[0]: row for row in self.bundle["sources"]}
        runtime_sources = {s["id"]: s for s in self.runtime["sources"]}
        self.assertEqual(set(bundle_rows), NEW_SOURCE_IDS)
        self.assertEqual(set(self.record["new_source_ids"]), NEW_SOURCE_IDS)
        self.assertEqual(set(self.record["added_to_item_source_ids"]), NEW_SOURCE_IDS)
        for source_id in NEW_SOURCE_IDS:
            source = runtime_sources[source_id]
            self.assertEqual(
                bundle_rows[source_id],
                [source["id"], source["title"], source["url"], source["supports"]],
            )
        self.assertEqual(self.record["source_bundle_sha256"], digest((ROOT / BUNDLE_PATH).read_bytes()))
        self.assertEqual(self.record["review_sha256"], digest((ROOT / REVIEW_PATH).read_bytes()))
        self.assertEqual(self.review["prior_source_checks"], self.base_review_raw and git_json(REVIEW_PATH)["source_checks"])

    def test_recheck_history_is_append_only_and_uses_exact_main_baseline(self):
        old_rows = self.base_register["substantive_rechecks"]
        rows = self.register["substantive_rechecks"]
        self.assertEqual(rows[:len(old_rows)], old_rows)
        self.assertEqual(sum(row == self.record for row in rows), 1)
        self.assertEqual(git_history.rewritten_revision(self.record["prior_revision"]), BASE)
        self.assertEqual(self.record["prior_review_sha256"], digest(self.base_review_raw))
        old_item = next(e for e in self.base_runtime["items"] if e["id"] == ITEM_ID)
        self.assertEqual(self.record["before_sha256"], digest(old_item["body"].encode("utf-8")))
        self.assertEqual(self.record["status"], "ai_source_rechecked_professional_pending")
        self.assertEqual(self.record["professional_review"]["status"], "pending")
        self.assertEqual(self.record["reviewed_at"], "2026-12-02")
        self.assertFalse(self.batch["publication_ready"])

    def test_live_coverage_counts_and_publication_state(self):
        audit = audit_drafts()
        self.assertEqual(self.coverage, audit)
        self.assertGreaterEqual(self.coverage["json_files_checked"], self.base_coverage["json_files_checked"] + 2)
        self.assertGreaterEqual(self.coverage["registry_sources"], self.base_coverage["registry_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(
            self.batch["counts_after_expected"]["json_files_checked"],
            self.base_coverage["json_files_checked"] + 2,
        )
        self.assertEqual(
            self.batch["counts_after_expected"]["source_registry"],
            self.base_coverage["registry_sources"] + len(NEW_SOURCE_IDS),
        )
        self.assertEqual(
            self.coverage["publication_completed_entries"],
            publication_report(ROOT, self.manifest)["publication_completed_entries"],
        )
        self.assertEqual(
            self.batch["counts_after_expected"]["core_verified"],
            self.base_coverage["publication_completed_entries"],
        )
        self.assertEqual(self.coverage["publication_ready"], False)
        before = self.batch["counts_before"]
        after = self.batch["counts_after_expected"]
        self.assertEqual(before["core_verified"], self.base_coverage["publication_completed_entries"])
        self.assertEqual(after["runtime_items"], len(self.base_runtime["items"]))
        self.assertEqual(after["runtime_sources"], len(self.base_runtime["sources"]) + len(NEW_SOURCE_IDS))
        self.assertEqual(after["substantive_rechecks"], len(self.base_register["substantive_rechecks"]) + 1)
        self.assertEqual(self.review["reader_copy_cleanup"], git_json(REVIEW_PATH)["reader_copy_cleanup"])


if __name__ == "__main__":
    unittest.main()
