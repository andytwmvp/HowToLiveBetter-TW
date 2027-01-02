"""第13章熱中暑降溫再審：處置安全、來源對應與歷史雜湊。"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from ci_language_policy import audit_drafts
from reader_copy_test_support import prior_review_snapshot
from retroactive_audit import assert_preserved_or_rechecked, validate_recheck_history
from review_contract import ROOT, publication_report, validate_runtime

BASE = "723debd33ffa0f01b4e66a70df00c774aa7cc9e2"
DATE = "2026-12-01"
DUE = "2027-03-01"
ITEM_ID = "TW-13-022"
ARTICLE_PATH = "locales/zh-TW/book/ch13/TW-13-022.md"
REVIEW_PATH = "localization/reviews/TW-13-022.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
BATCH_PATH = "localization/ch13-heatstroke-cooling-recheck-20261201.json"
BUNDLE_PATH = "localization/tw-edition/sources/ch13-heatstroke-cooling-recheck-20261201.json"
NEW_SOURCE_IDS = {
    "ch13_heat_hpa_firstaid_20261201",
    "ch13_heat_niosh_20261201",
    "ch13_heat_aha_firstaid_20261201",
    "ch13_heat_wms_guideline_20261201",
    "ch13_heat_monitor_metadata_20261201",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_json(revision, path):
    raw = subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)
    return json.loads(raw)


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


class Chapter13HeatstrokeCoolingRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.runtime_item = next(x for x in cls.runtime["items"] if x["id"] == ITEM_ID)
        cls.runtime_sources = {x["id"]: x for x in cls.runtime["sources"]}
        cls.manifest = read_json("localization/manifest.json")
        cls.manifest_item = next(x for x in cls.manifest["entries"] if x["id"] == ITEM_ID)
        cls.review = read_json(REVIEW_PATH)
        cls.register = read_json(REGISTER_PATH)
        cls.batch = read_json(BATCH_PATH)
        cls.batch_item = cls.batch["items"][0]
        if cls.runtime_item["reviewed_at"] != DATE:
            snapshot = prior_review_snapshot(cls(), ITEM_ID, "2027-01-02")
            cls.runtime_item = snapshot["item"]
            cls.manifest_item = snapshot["manifest"]
            cls.review = snapshot["review"]
        cls.baseline_runtime = git_json(BASE, "localization/tw-edition/runtime.json")
        cls.baseline_item = next(x for x in cls.baseline_runtime["items"] if x["id"] == ITEM_ID)
        cls.baseline_review_raw = subprocess.check_output(
            ["git", "show", f"{BASE}:{REVIEW_PATH}"], cwd=ROOT
        )
        cls.baseline_register = git_json(BASE, REGISTER_PATH)
        cls.baseline_coverage = git_json(BASE, "localization/tw-edition/coverage.json")

    def baseline_snapshot_review(self):
        if self.review["reviewed_at"] == DATE and self.runtime["items"]:
            row = next(r for r in reversed(self.register["substantive_rechecks"])
                       if r["id"] == ITEM_ID and r["reviewed_at"] == "2027-01-02")
            return subprocess.check_output(["git", "show", row["prior_revision"] + ":" + REVIEW_PATH], cwd=ROOT)
        return (ROOT / REVIEW_PATH).read_bytes()

    def test_current_body_runtime_manifest_review_and_hashes_match(self):
        article_raw = self.runtime_item["body"].encode()
        article = article_raw.decode("utf-8")
        digest = sha256(article_raw)
        self.assertEqual(self.runtime_item["body"], article)
        self.assertEqual(self.runtime_item["target_path"], ARTICLE_PATH)
        self.assertEqual(self.runtime_item["reviewed_at"], DATE)
        self.assertEqual(self.runtime_item["review_due_at"], DUE)
        self.assertEqual(self.review["target_path"], ARTICLE_PATH)
        self.assertEqual(self.review["target_sha256"], digest)
        self.assertEqual(self.review["source_reviewed_sha256"], digest)
        self.assertEqual(self.batch_item["before_sha256"], sha256(self.baseline_item["body"].encode()))
        self.assertEqual(self.batch_item["after_sha256"], digest)
        self.assertNotEqual(self.batch_item["before_sha256"], self.batch_item["after_sha256"])
        self.assertEqual(self.batch_item["prior_review_sha256"], sha256(self.baseline_review_raw))
        self.assertEqual(self.batch_item["review_sha256"], sha256(self.baseline_snapshot_review()))
        self.assertEqual(self.batch_item["source_reviewed_sha256"], digest)

    def test_review_sources_runtime_manifest_and_bundle_are_exactly_aligned(self):
        source_ids = self.runtime_item["source_ids"]
        self.assertEqual(self.manifest_item["sources"], source_ids)
        self.assertEqual(self.review["source_ids"], source_ids)
        self.assertEqual([x["source_id"] for x in self.review["source_checks"]], source_ids)
        self.assertEqual(self.batch_item["source_ids"], source_ids)
        self.assertEqual(set(self.batch["new_source_ids"]), NEW_SOURCE_IDS)
        self.assertEqual(set(source_ids) - NEW_SOURCE_IDS, {
            "ch13_heat_monitor_csv_20261110",
            "ch13_firstaid_mnd",
            "ch13_firstaid_ntfd_cpr",
        })

        bundle = read_json(BUNDLE_PATH)
        self.assertEqual(git_history.rewritten_revision(bundle["baseline_main_sha"]), BASE)
        self.assertEqual({row[0] for row in bundle["sources"]}, NEW_SOURCE_IDS)
        bundle_digest = sha256((ROOT / BUNDLE_PATH).read_bytes())
        self.assertEqual(self.batch["source_bundle_sha256"], bundle_digest)
        self.assertEqual(self.batch_item["source_bundle_sha256"], bundle_digest)
        self.assertEqual(self.batch_item["source_records_reused"], [
            "ch13_heat_monitor_csv_20261110",
            "ch13_firstaid_mnd",
            "ch13_firstaid_ntfd_cpr",
        ])
        for check in self.review["source_checks"]:
            with self.subTest(source_id=check["source_id"]):
                self.assertIn(check["source_id"], self.runtime_sources)
                self.assertEqual(check["url"], self.runtime_sources[check["source_id"]]["url"])
                self.assertTrue(check["claim"].strip())
                self.assertTrue(check["supporting_passage"].strip())

    def test_revised_emergency_instructions_and_frequency_limits_are_present(self):
        body = self.runtime_item["body"]
        for phrase in (
            "立即打119", "意識混亂是立即求援和降溫的警訊",
            "確保口鼻一直離水", "患者叫不醒、正在抽搐、反覆嘔吐、呼吸不穩",
            "改用冷水淋濕大面積皮膚並搧風", "依119派遣員指示",
            "未涵蓋所有醫療院所", "不能拿來推算個人發生率",
            "2026年1月1日至10月26日有2,919人次",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, body)
        for internal_copy in ("AI輔助", "本批", "尚未取得專業審閱", "fork", "工作進度"):
            self.assertNotIn(internal_copy, body)
        self.assertEqual(len(self.review["statistics_assessed"]), 3)
        for stat in self.review["statistics_assessed"]:
            self.assertIsNone(stat["denominator"])
            self.assertIn("不能計算發生率或個人機率", stat["denominator_definition"])
            self.assertEqual(stat["snapshot_sha256"], "de59b386382753110b1b0be3ded3debba2102661385b614a0e6921af11ae76b8")
            self.assertEqual(stat["snapshot_rows_including_header"], 29309)

    def test_recheck_history_is_append_only_and_preserves_retired_source_hashes(self):
        prior_rows = self.baseline_register["substantive_rechecks"]
        rows = self.register["substantive_rechecks"]
        self.assertEqual(rows[:len(prior_rows)], prior_rows)
        matching = [x for x in rows if x.get("id") == ITEM_ID and x.get("reviewed_at") == DATE]
        self.assertEqual(len(matching), 1)
        self.assertEqual(matching[0], self.batch_item)
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(self.batch["reviewed_at"], DATE)
        self.assertEqual(self.batch["review_due_at"], DUE)
        self.assertEqual(self.batch["risk_order"], [ITEM_ID])
        self.assertFalse(self.batch["publication_ready"])
        self.assertFalse(self.batch["professional_review"]["obtained"])
        for retired in matching[0]["retired_sources"]:
            with self.subTest(retired=retired["id"]):
                self.assertEqual(len(retired["prior_source_sha256"]), 64)
        old_review = json.loads(self.baseline_review_raw)
        self.assertNotEqual(old_review["source_ids"], self.baseline_item["source_ids"])
        self.assertEqual(self.review["source_ids"], self.runtime_item["source_ids"])
        assert_preserved_or_rechecked(self, self.runtime_item, next(i for i in read_json("localization/tw-edition/runtime.json")["items"] if i["id"] == ITEM_ID))

    def test_coverage_increments_sources_and_history_without_promoting_publication(self):
        coverage = read_json("localization/tw-edition/coverage.json")
        live = audit_drafts()
        self.assertEqual(coverage, live)
        before = self.batch["counts_before"]
        after = self.batch["counts_after"]
        self.assertEqual(before["core_reviewed_entries"], self.baseline_coverage["core_reviewed_entries"])
        self.assertEqual(after["core_reviewed_entries"], before["core_reviewed_entries"])
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["source_registry"], before["source_registry"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["substantive_rechecks"], before["substantive_rechecks"] + 1)
        self.assertEqual(after["json_files_checked"], before["json_files_checked"] + 2)
        self.assertGreaterEqual(coverage["publication_completed_entries"], self.baseline_coverage["publication_completed_entries"])
        self.assertFalse(coverage["publication_ready"])
        report = publication_report(manifest=self.manifest)
        self.assertTrue(report["publication_completed_entries"] >= self.baseline_coverage["publication_completed_entries"])
        self.assertFalse(report["publication_ready"])
        self.assertFalse(any(x.startswith(ITEM_ID + ":") for x in report["publication_blockers"]))


if __name__ == "__main__":
    unittest.main()
