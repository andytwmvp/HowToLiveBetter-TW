"""Validate the Dec. 3 Taiwan seizure and hypoglycemia re-review."""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from reader_copy_test_support import snapshot_before_later_review
from retroactive_audit import assert_preserved_or_rechecked
from review_contract import ROOT, publication_report, validate_runtime
from ci_language_policy import audit_drafts


BASE = "ee54b7fccbcc1a5c5496a4ce2cb139b04d5d521b"
ITEM_IDS = ("TW-13-016", "TW-13-017")
BATCH_PATH = "localization/ch13-seizure-hypoglycemia-recheck-20261203.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
SOURCE_BUNDLE_PATH = "localization/tw-edition/sources/ch13-seizure-hypoglycemia-recheck-20261203.json"
NEW_SOURCE_IDS = {
    "ch13_seizure_tpe_20261203",
    "ch13_seizure_ntuh_postictal_20261203",
    "ch13_hypo_hpa_20261203",
    "ch13_hypo_tda_guideline_20261203",
    "ch13_hypo_taiwan_ed_rate_20261203",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git_json(revision, path):
    return json.loads(subprocess.check_output(
        ["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT, text=True
    ))


class TaiwanSeizureHypoglycemiaRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime(ROOT)
        cls.runtime_items = {item["id"]: item for item in cls.runtime["items"]}
        cls.runtime_sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = read_json("localization/manifest.json")
        cls.manifest_items = {row["id"]: row for row in cls.manifest["entries"]}
        cls.reviews = {item_id: read_json(f"localization/reviews/{item_id}.json") for item_id in ITEM_IDS}
        cls.batch = read_json(BATCH_PATH)
        cls.batch_items = {row["id"]: row for row in cls.batch["items"]}
        cls.register = read_json(REGISTER_PATH)
        cls.history = cls.register["substantive_rechecks"]
        cls.source_bundle = read_json(SOURCE_BUNDLE_PATH)
        cls.coverage = read_json("localization/tw-edition/coverage.json")
        cls.publication = publication_report(ROOT, cls.manifest)
        cls.baseline_runtime = git_json(BASE, "localization/tw-edition/runtime.json")
        cls.baseline_items = {row["id"]: row for row in cls.baseline_runtime["items"]}
        cls.baseline_register = git_json(BASE, REGISTER_PATH)
        cls.baseline_coverage = git_json(BASE, "localization/tw-edition/coverage.json")
        cls.source_registry = {}
        for path in (ROOT / "localization/tw-edition/sources").glob("*.json"):
            for row in json.loads(path.read_text(encoding="utf-8"))["sources"]:
                cls.source_registry[row[0]] = row

    def test_articles_runtime_reviews_and_manifest_are_synchronized(self):
        for item_id in ITEM_IDS:
            article_path = f"locales/zh-TW/book/ch13/{item_id}.md"
            review_path = f"localization/reviews/{item_id}.json"
            # This batch is an immutable historical snapshot. Verify the live
            # item against the append-only review chain before checking its
            # original December 3 snapshot.
            runtime = self.runtime_items[item_id]
            manifest = self.manifest_items[item_id]
            review = self.reviews[item_id]
            if item_id == "TW-13-016":
                snapshot = snapshot_before_later_review(self, item_id, "2026-12-03")
                runtime, review, manifest = snapshot["item"], snapshot["review"], snapshot["manifest"]
                article = runtime["body"].encode("utf-8")
                revision = next(r["prior_revision"] for r in self.history
                                if r["id"] == item_id and r["reviewed_at"] == "2026-12-30")
                review_bytes = subprocess.check_output(
                    ["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{review_path}")], cwd=ROOT)
            elif item_id == "TW-13-017":
                revision = "ed3eb290d0554b0d7fefe10ccc489d50e3cc4601"
                historical = git_json(revision, "localization/tw-edition/runtime.json")
                historical_item = next(x for x in historical["items"] if x["id"] == item_id)
                assert_preserved_or_rechecked(self, historical_item, runtime)
                runtime = historical_item
                manifest = next(x for x in git_json(revision, "localization/manifest.json")["entries"] if x["id"] == item_id)
                review = git_json(revision, review_path)
                article = subprocess.check_output(["git", "show", f"{revision}:{article_path}"], cwd=ROOT)
                review_bytes = subprocess.check_output(["git", "show", f"{revision}:{review_path}"], cwd=ROOT)
            else:
                article = (ROOT / article_path).read_bytes()
                review_bytes = (ROOT / review_path).read_bytes()
            body = article.decode("utf-8")
            body_sha = digest(article)
            batch_item = self.batch_items[item_id]

            self.assertEqual(body, runtime["body"])
            self.assertEqual(body_sha, review["target_sha256"])
            self.assertEqual(body_sha, review["source_reviewed_sha256"])
            self.assertEqual(body_sha, batch_item["after_sha256"])
            self.assertEqual(body_sha, batch_item["source_reviewed_sha256"])
            self.assertEqual(runtime["source_ids"], manifest["sources"])
            self.assertEqual(runtime["source_ids"], batch_item["source_ids"])
            self.assertEqual(runtime["review_status"], "source_checked")
            self.assertEqual((runtime["reviewed_at"], runtime["review_due_at"]), ("2026-12-03", "2027-03-03"))
            self.assertEqual((manifest["verified_at"], review["reviewed_at"]), ("2026-12-03", "2026-12-03"))
            self.assertEqual(review["review_due_at"], "2027-03-03")
            self.assertIn("非獨立醫療", review["reviewer"])

            body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", body))
            review_urls = {row["url"] for row in review["source_checks"]}
            runtime_urls = {self.runtime_sources[source_id]["url"] for source_id in runtime["source_ids"]}
            self.assertEqual(body_urls, review_urls)
            self.assertEqual(body_urls, runtime_urls)
            self.assertEqual(batch_item["review_sha256"], digest(review_bytes))
            self.assertEqual(review["source_bundle_path"], SOURCE_BUNDLE_PATH)
            self.assertEqual(review["source_bundle_sha256"], digest((ROOT / SOURCE_BUNDLE_PATH).read_bytes()))
            self.assertEqual(batch_item["source_bundle_sha256"], review["source_bundle_sha256"])

    def test_seizure_and_low_blood_glucose_actions_are_explicit_and_safe(self):
        seizure = snapshot_before_later_review(self, "TW-13-016", "2026-12-03")["item"]["body"]
        hypo = self.runtime_items["TW-13-017"]["body"]
        self.assertIn("抽搐超過五分鐘、連續抽搐兩次以上或發作時受傷，立即撥119", seizure)
        self.assertIn("患者沒有正常呼吸時，立即撥119並開始CPR", seizure)
        self.assertIn("抽搐時不要強行壓制四肢、搬動患者", seizure)
        self.assertIn("把手指、湯匙、毛巾等物品塞進嘴裡", seizure)
        self.assertLess(seizure.index("立即撥119"), seizure.index("沒有提供全國首次抽搐事件"))

        self.assertIn("意識清楚且能安全吞嚥", hypo)
        self.assertIn("低於70 mg/dL", hypo)
        self.assertIn("約15公克", hypo)
        self.assertIn("症狀仍未改善時應立即就醫", hypo)
        self.assertIn("叫不醒、抽搐、意識明顯改變或吞嚥不安全", hypo)
        self.assertIn("立即撥119", hypo)
        self.assertIn("不要餵食、灌水", hypo)
        self.assertIn("2026年最新全台發生率、所有低血糖事件或個人機率", hypo)

    def test_hypoglycemia_stat_keeps_the_study_population_and_event_limits(self):
        review = self.reviews["TW-13-017"]
        body = self.runtime_items["TW-13-017"]["body"]
        stats = {row["kind"]: row for row in review["statistics_assessed"]}
        event_rate = stats["administrative_ed_event_rate"]
        unavailable = stats["frequency_not_estimated"]

        self.assertIn("2013年65歲以上", body)
        self.assertIn("男性每千名相應研究對象每年12.90件、女性14.81件", body)
        self.assertIn("沒有公布這兩個分層的原始事件數與患者數", body)
        self.assertEqual(event_rate["value"], {"men": 12.9, "women": 14.81})
        self.assertEqual(event_rate["period"], "2013年；研究觀察期2006至2013年")
        self.assertEqual(event_rate["scope"], "臺灣健保資料研究族群，不是全體居民抽樣調查")
        self.assertIsNone(event_rate["numerator"])
        self.assertIsNone(event_rate["denominator"])
        self.assertIn("ICD-9-CM 251.0、251.1或251.2", event_rate["event_definition"])
        self.assertIn("可能重複計入同一人", event_rate["limitations"])
        self.assertIsNone(unavailable["numerator"])
        self.assertIsNone(unavailable["denominator"])
        self.assertIn("非獨立醫療", review["reviewer"])

    def test_append_only_history_preserves_previous_bodies_reviews_and_sources(self):
        old_history = self.baseline_register["substantive_rechecks"]
        self.assertEqual(self.history[:len(old_history)], old_history)
        for item_id in ITEM_IDS:
            article_path = f"locales/zh-TW/book/ch13/{item_id}.md"
            review_path = f"localization/reviews/{item_id}.json"
            baseline_body = subprocess.check_output(
                ["git", "show", f"{BASE}:{article_path}"], cwd=ROOT
            )
            baseline_review = subprocess.check_output(
                ["git", "show", f"{BASE}:{review_path}"], cwd=ROOT
            )
            item = self.batch_items[item_id]
            prior_rows = [row for row in old_history if row["id"] == item_id]
            rows = [row for row in self.history if row["id"] == item_id]
            current_rows = [row for row in rows if row.get("reviewed_at") == "2026-12-03"]

            self.assertGreaterEqual(len(rows), len(prior_rows) + 1)
            self.assertEqual(len(current_rows), 1)
            self.assertEqual(current_rows[0], item)
            self.assertEqual(item["previous_body"].encode("utf-8"), baseline_body)
            self.assertEqual(item["before_sha256"], digest(baseline_body))
            self.assertEqual(item["prior_review_sha256"], digest(baseline_review))
            self.assertEqual(item["prior_source_reviewed_sha256"], digest(baseline_body))
            old_sources = {row["id"]: row for row in self.baseline_runtime["sources"]}
            for source_id in item["previous_source_ids"]:
                self.assertEqual(self.runtime_sources[source_id], old_sources[source_id])

    def test_source_bundle_and_coverage_counts_match_generated_data(self):
        rows = self.source_bundle["sources"]
        self.assertEqual({row[0] for row in rows}, NEW_SOURCE_IDS)
        self.assertEqual(set(self.batch["new_source_ids"]), NEW_SOURCE_IDS)
        self.assertEqual(self.batch["source_bundle_sha256"], digest((ROOT / SOURCE_BUNDLE_PATH).read_bytes()))
        for source_id, title, url, supports in rows:
            runtime = self.runtime_sources[source_id]
            self.assertEqual((runtime["title"], runtime["url"], runtime["supports"]), (title, url, supports))
            self.assertEqual(runtime["accessed_at"], "2026-12-03")
        self.assertIsNone(self.runtime_sources["ch13_hypo_tda_guideline_20261203"]["published_at"])
        self.assertEqual(len(self.runtime_sources), len(self.runtime["sources"]))

        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(self.batch["counts_before"]["json_files_checked"], self.baseline_coverage["json_files_checked"])
        self.assertEqual(self.batch["counts_after"]["json_files_checked"], self.baseline_coverage["json_files_checked"] + 2)
        self.assertEqual(self.batch["counts_after"]["source_registry"], self.baseline_coverage["registry_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(self.batch["counts_after"]["runtime_sources"], self.batch["counts_before"]["runtime_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(self.batch["counts_after"]["substantive_rechecks"], len(self.baseline_register["substantive_rechecks"]) + len(ITEM_IDS))
        # The batch count is an immutable snapshot. Current coverage can grow
        # when later evidence files are added, so compare it with the live
        # audit instead of rewriting the historical batch record.
        self.assertEqual(self.coverage, audit_drafts())
        self.assertEqual(self.coverage["registry_sources"], len(self.source_registry))
        self.assertEqual(self.coverage["publication_completed_entries"], self.publication["publication_completed_entries"])
        self.assertEqual(self.batch["counts_after"]["publication_completed_entries"], self.baseline_coverage["publication_completed_entries"])
        self.assertEqual(self.coverage["publication_ready"], False)
        self.assertEqual(self.batch["counts_after"]["publication_ready"], False)


if __name__ == "__main__":
    unittest.main()
