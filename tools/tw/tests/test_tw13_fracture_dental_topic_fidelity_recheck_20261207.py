"""2026-12-07 第2、13章口腔、飲酒介入與緊急處置實質再審。"""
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

from retroactive_audit import validate_recheck_history
from review_contract import validate_runtime

BASE = "03e131c64382d5e0896d4c7400b7da1492163bc9"
DATE = "2026-12-07"
DUE = "2027-03-07"
IDS = ("TW-02-010", "TW-02-021", "TW-13-041", "TW-13-048")
NEW_SOURCE_IDS = {
    "tw02_taipei_tooth_mortality_cohort_2015",
    "tw02_tooth_mortality_meta_2026",
    "tw02_cochrane_brief_alcohol_2018",
    "tw02_bmj_japan_ultrabrief_2025",
    "urgent_fracture_nantou_119_20251228",
    "urgent_fracture_tainan_ems_20261207",
    "urgent_dental_mohw_directory_20261207",
}
BATCH_PATH = "localization/tw13-fracture-dental-topic-fidelity-recheck-20261207.json"
SOURCE_PATH = "localization/tw-edition/sources/tw13-fracture-dental-topic-fidelity-recheck-20261207.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_json(revision, path):
    raw = subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)
    return json.loads(raw)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


class TopicFidelityRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.manifest = {row["id"]: row for row in read_json("localization/manifest.json")["entries"]}
        cls.reviews = {key: read_json(f"localization/reviews/{key}.json") for key in IDS}
        cls.register = read_json(REGISTER_PATH)
        cls.batch = read_json(BATCH_PATH)
        cls.batch_items = {row["id"]: row for row in cls.batch["items"]}
        cls.bundle = read_json(SOURCE_PATH)
        cls.coverage = read_json("localization/tw-edition/coverage.json")
        cls.base_runtime = git_json(BASE, "localization/tw-edition/runtime.json")
        cls.base_register = git_json(BASE, REGISTER_PATH)
        cls.base_reviews = {key: git_json(BASE, f"localization/reviews/{key}.json") for key in IDS}

    def test_batch_and_review_history_are_hash_bound_and_append_only(self):
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(self.batch["reviewed_at"], DATE)
        self.assertEqual(self.batch["review_due_at"], DUE)
        self.assertFalse(self.batch["publication_ready"])
        self.assertEqual(set(self.batch_items), set(IDS))
        self.assertEqual(set(self.batch["new_source_ids"]), NEW_SOURCE_IDS)
        self.assertEqual(self.batch["counts_after"]["substantive_rechecks"],
                         self.batch["counts_before"]["substantive_rechecks"] + len(IDS))
        self.assertEqual(self.batch["counts_after"]["runtime_sources"],
                         self.batch["counts_before"]["runtime_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(self.batch["counts_after"]["source_registry"],
                         self.batch["counts_before"]["source_registry"] + len(NEW_SOURCE_IDS))
        self.assertEqual(self.batch["counts_after"]["core_reviewed_entries"],
                         self.batch["counts_before"]["core_reviewed_entries"])
        self.assertEqual(self.batch["source_bundle_sha256"], sha256((ROOT / SOURCE_PATH).read_bytes()))

        previous_rows = self.base_register["substantive_rechecks"]
        rows = self.register["substantive_rechecks"]
        self.assertEqual(rows[:len(previous_rows)], previous_rows)
        for field in ("draft_substantive_rechecks", "reader_copy_cleanups"):
            baseline = self.base_register[field]
            self.assertEqual(self.register[field][:len(baseline)], baseline)

        for item_id in IDS:
            with self.subTest(item_id=item_id):
                item = self.items[item_id]
                review = self.reviews[item_id]
                batch_item = self.batch_items[item_id]
                body_bytes = (ROOT / item["target_path"]).read_bytes()
                body_sha = sha256(body_bytes)
                self.assertEqual(body_bytes.decode("utf-8"), item["body"])
                self.assertEqual(batch_item["reviewed_at"], DATE)
                self.assertEqual(review["reviewed_at"], DATE)
                self.assertEqual(review["review_due_at"], DUE)
                self.assertEqual(review["target_sha256"], body_sha)
                self.assertEqual(review["source_reviewed_sha256"], body_sha)
                self.assertEqual(batch_item["after_sha256"], body_sha)
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertEqual(self.manifest[item_id]["sources"], item["source_ids"])
                self.assertEqual(self.manifest[item_id]["verified_at"], DATE)
                self.assertEqual(self.manifest[item_id]["target_path"], item["target_path"])
                self.assertEqual(item["review_status"], "source_checked")

                history = [row for row in rows if row["id"] == item_id and row["reviewed_at"] == DATE]
                self.assertEqual(len(history), 1)
                row = history[0]
                self.assertEqual(row["after_sha256"], body_sha)
                self.assertEqual(row["source_ids"], item["source_ids"])
                self.assertEqual(row["source_checks"], review["source_checks"])
                self.assertEqual(row["limits"], review["limits"])
                self.assertEqual(batch_item["source_checks"], review["source_checks"])
                self.assertEqual(batch_item["statistics_assessed"], review["statistics_assessed"])
                self.assertEqual(batch_item["review_sha256"], sha256((ROOT / f"localization/reviews/{item_id}.json").read_bytes()))
                self.assertEqual(row["review_sha256"], batch_item["review_sha256"])

                refs = set(re.findall(r"\]\((https?://[^)]+)\)", item["body"]))
                expected_urls = {self.sources[source_id]["url"] for source_id in item["source_ids"]}
                self.assertEqual(refs, expected_urls)
                self.assertEqual({check["url"] for check in review["source_checks"]}, expected_urls)
                self.assertTrue(review["professional_review"]["required"])
                self.assertFalse(review["professional_review"]["obtained"])
                validate_recheck_history(ROOT, row, item)

    def test_source_bundle_and_statistics_match_runtime_sources(self):
        self.assertEqual(git_history.rewritten_revision(self.bundle["baseline_main_sha"]), BASE)
        self.assertEqual(self.bundle["checked_at"], DATE)
        self.assertEqual({row[0] for row in self.bundle["sources"]}, NEW_SOURCE_IDS)
        for source_id, title, url, supports in self.bundle["sources"]:
            source = self.sources[source_id]
            self.assertEqual((source["title"], source["url"], source["supports"]), (title, url, supports))

        for item_id in IDS:
            for statistic in self.reviews[item_id]["statistics_assessed"]:
                for field in ("topic", "unit", "period", "geographic_scope", "population",
                              "numerator", "denominator", "denominator_definition", "event_definition",
                              "data_type", "source_ids", "accessed_at", "limitations"):
                    self.assertIn(field, statistic, f"{item_id}: {field}")
                    if field in {"numerator", "denominator"} and statistic.get("kind") == "frequency_not_estimated":
                        self.assertIsNone(statistic[field])
                        self.assertTrue(statistic["denominator_definition"])
                        self.assertTrue(statistic["limitations"])
                    else:
                        self.assertIsNotNone(statistic[field], f"{item_id}: {field}")
                self.assertIsInstance(statistic["source_ids"], list)
                self.assertTrue(statistic["source_ids"])

        cohort = next(row for row in self.reviews["TW-02-010"]["statistics_assessed"]
                      if row.get("kind") == "taiwan_retrospective_cohort_association")
        self.assertEqual(cohort["value"]["deaths"], 3530)
        self.assertEqual(cohort["denominator"], "55,651名分析樣本、177,601人年")
        meta = next(row for row in self.reviews["TW-02-010"]["statistics_assessed"]
                    if "統合分析" in row["topic"])
        self.assertEqual(meta["source_ids"], ["tw02_tooth_mortality_meta_2026"])
        self.assertIsInstance(meta["data_type"], str)

        prevalence = self.reviews["TW-13-048"]["statistics_assessed"][0]
        self.assertEqual(prevalence["value"]["prevalence_percent"], 19.9)
        self.assertEqual(prevalence["denominator"], "6,312名受檢高中生")
        self.assertEqual(prevalence["source_ids"], ["urgent_dental_tw2009"])
        self.assertIn("不能代表全臺", prevalence["limitations"])

    def test_reader_changes_keep_local_context_and_distinguish_evidence(self):
        oral = self.items["TW-02-010"]["body"]
        self.assertIn("臺北市政府長者健康檢查", oral)
        self.assertIn("不代表全臺人口或個人死亡機率", oral)
        self.assertIn("不能證明補牙或裝假牙能降低死亡率", oral)
        fidelity = self.reviews["TW-02-010"]["topic_fidelity_review"]
        self.assertTrue(fidelity["current_reassessment"]["historical_claim_decisions_preserved"])
        self.assertEqual(fidelity["historical_claim_decisions"],
                         self.base_reviews["TW-02-010"]["topic_fidelity_review"]["historical_claim_decisions"])

        alcohol = self.items["TW-02-021"]["body"]
        self.assertIn("總時間未滿60分鐘", alcohol)
        self.assertIn("不到1分鐘", alcohol)
        self.assertIn("沒有顯示飲酒量下降", alcohol)
        self.assertIn("事後分析", alcohol)

        fracture = self.items["TW-13-041"]["body"]
        self.assertIn("即使看不出變形，也應在安全位置撥119", fracture)
        self.assertIn("不要扶著疑似重大骨折者勉強走到車邊", fracture)
        self.assertIn("沒有臺灣全國同口徑", self.reviews["TW-13-041"]["frequency_assessment"])

        dental = self.items["TW-13-048"]["body"]
        self.assertIn("入口頁標示最後更新日為2026年12月4日", dental)
        self.assertIn("資料更新時間則為2026年1月26日", dental)
        self.assertIn("入口頁更新日期不代表附件名單同步更新", dental)
        self.assertIn("不是整顆恆牙脫落發生率", dental)


if __name__ == "__main__":
    unittest.main()
