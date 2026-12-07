"""Hash-bound, emergency-first rechecks for stroke and cardiac navigation."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))

import retroactive_audit as audit
from review_contract import validate_runtime

BASE = "dd3ba4f22b846d45a1ba76f7361155ac59913945"
DATE = "2026-12-08"
DUE = "2027-03-08"
IDS = ("TW-NAV-001", "TW-NAV-002")
BATCH = "localization/nav-stroke-cardiac-recheck-20261208.json"
BUNDLE = "localization/tw-edition/sources/nav-stroke-cardiac-recheck-20261208.json"
REGISTER = "localization/retroactive-review-register-20261019.json"
NEW_SOURCE_IDS = {
    "hpa_stroke_signs_20261208",
    "mohw_public_cpr_aed_2021",
    "nav_mohw_death_rate_definition_20261208",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_json(revision, path):
    return json.loads(subprocess.check_output(
        ["git", "show", f"{revision}:{path}"], cwd=ROOT, text=True
    ))


def sha(data):
    return hashlib.sha256(data).hexdigest()


class StrokeCardiacNavigationRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.batch = read_json(BATCH)
        cls.batch_items = {row["id"]: row for row in cls.batch["items"]}
        cls.bundle = read_json(BUNDLE)
        cls.register = read_json(REGISTER)
        cls.history_rows = {
            row["id"]: row for row in cls.register["substantive_rechecks"]
            if row.get("reviewed_at") == DATE
        }
        cls.base_runtime = git_json(BASE, "localization/tw-edition/runtime.json")
        cls.base_register = git_json(BASE, REGISTER)
        cls.base_items = {row["id"]: row for row in cls.base_runtime["items"]}
        cls.base_sources = {row["id"]: row for row in cls.base_runtime["sources"]}

    def test_hashes_sources_and_append_only_review_history(self):
        self.assertEqual(self.batch["baseline_main_sha"], BASE)
        self.assertEqual(self.batch["reviewed_at"], DATE)
        self.assertEqual(self.batch["review_due_at"], DUE)
        self.assertFalse(self.batch["professional_review"]["obtained"])
        self.assertEqual(set(self.batch_items), set(IDS))
        self.assertEqual(set(self.batch["new_source_ids"]), NEW_SOURCE_IDS)
        self.assertEqual({row[0] for row in self.bundle["sources"]}, NEW_SOURCE_IDS)
        self.assertEqual(self.bundle["baseline_main_sha"], BASE)
        self.assertEqual(self.bundle["checked_at"], DATE)
        self.assertEqual(
            self.batch["source_bundle_sha256"],
            sha((ROOT / BUNDLE).read_bytes()),
        )

        old_rows = self.base_register["substantive_rechecks"]
        rows = self.register["substantive_rechecks"]
        self.assertEqual(rows[:len(old_rows)], old_rows)
        appended = rows[len(old_rows):]
        self.assertEqual([row["id"] for row in appended], list(IDS))

        for item_id in IDS:
            with self.subTest(item_id=item_id):
                item = self.items[item_id]
                batch_record = self.batch_items[item_id]
                record = self.history_rows[item_id]
                review = read_json(f"localization/reviews/{item_id}.json")
                body_bytes = item["body"].encode("utf-8")
                digest = sha(body_bytes)
                body_path = ROOT / "localization/tw-edition/runtime.json"
                on_disk = json.loads(body_path.read_text(encoding="utf-8"))
                disk_item = next(row for row in on_disk["items"] if row["id"] == item_id)
                self.assertEqual(item, disk_item)
                self.assertEqual(digest, record["after_sha256"])
                self.assertEqual(digest, batch_record["after_sha256"])
                self.assertEqual(digest, review["target_sha256"])
                self.assertEqual(digest, review["source_reviewed_sha256"])
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertEqual(record["source_ids"], item["source_ids"])
                self.assertEqual(batch_record["source_ids"], item["source_ids"])
                self.assertEqual(review["reviewed_at"], DATE)
                self.assertEqual(review["review_due_at"], DUE)
                self.assertTrue(review["professional_review"]["required"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(review["professional_review"]["status"], "pending")
                self.assertEqual(record["status"], "ai_source_rechecked_professional_pending")
                self.assertEqual(record["review_sha256"], sha(
                    (ROOT / f"localization/reviews/{item_id}.json").read_bytes()
                ))
                self.assertEqual(record["source_checks"], review["source_checks"])
                self.assertEqual(record["limits"], review["limits"])
                source_urls = {self.sources[sid]["url"] for sid in item["source_ids"]}
                self.assertEqual({row["url"] for row in review["source_checks"]}, source_urls)
                self.assertEqual({sid for sid in item["source_ids"] if sid in NEW_SOURCE_IDS},
                                 set(record["new_source_ids"]))
                self.assertTrue(record["source_checks"])
                self.assertTrue(record["statistics_assessed"])
                statistic = record["statistics_assessed"][0]
                for field in (
                    "unit", "period", "geographic_scope", "population", "numerator",
                    "denominator", "denominator_definition", "event_definition",
                    "data_type", "source_ids", "accessed_at", "limitations",
                ):
                    self.assertTrue(statistic[field], f"{item_id}: missing {field}")
                self.assertIn("年中人口", statistic["denominator_definition"])
                self.assertIn("不", statistic["limitations"])
                tracked = next(row for row in self.register["tracked_formal_items"]
                               if row["id"] == item_id)
                self.assertEqual(tracked["prior_reviewer_date"], DATE)
                self.assertEqual(tracked["prior_source_ids"], item["source_ids"])
                self.assertEqual(tracked["new_standard_substantive_review"], record["status"])
                audit.validate_recheck_history(ROOT, record, item)

    def test_source_bundle_is_exact_and_retired_sources_remain_unchanged(self):
        rows = {row[0]: row for row in self.bundle["sources"]}
        for source_id, title, url, supports in self.bundle["sources"]:
            source = self.sources[source_id]
            self.assertEqual((source["title"], source["url"], source["supports"]),
                             (title, url, supports))

        for item_id, record in self.batch_items.items():
            for retired in record["retired_sources"]:
                prior = self.base_sources[retired["id"]]
                self.assertEqual(self.sources[retired["id"]], prior)
                self.assertEqual(retired["prior_source_sha256"], sha(
                    json.dumps(prior, ensure_ascii=False, sort_keys=True).encode("utf-8")
                ))
                self.assertTrue(retired["replacement_ids"])
                self.assertTrue(set(retired["replacement_ids"]).issubset(
                    set(self.items[item_id]["source_ids"])
                ))
        self.assertEqual(set(rows), NEW_SOURCE_IDS)

    def test_counts_track_live_coverage_and_append_only_records(self):
        coverage = read_json("localization/tw-edition/coverage.json")
        current_counts = self.batch["counts_after"]
        self.assertEqual(current_counts["core_reviewed_entries"],
                         coverage["publication_completed_entries"])
        self.assertEqual(current_counts["runtime_items"], len(self.runtime["items"]))
        self.assertEqual(current_counts["runtime_sources"], len(self.runtime["sources"]))
        self.assertEqual(current_counts["source_registry"], coverage["registry_sources"])
        self.assertEqual(current_counts["json_files_checked"],
                         coverage["json_files_checked"])
        self.assertEqual(current_counts["coverage_json_files"],
                         coverage["json_files_checked"])
        self.assertEqual(current_counts["substantive_rechecks"],
                         len(self.register["substantive_rechecks"]))
        self.assertEqual(current_counts["reader_copy_cleanups"],
                         len(self.register["reader_copy_cleanups"]))
        self.assertEqual(current_counts["publication_ready"], coverage["publication_ready"])
        self.assertEqual(current_counts["unresolved_source_id_kinds"],
                         len(coverage["unresolved_source_ids"]))
        self.assertEqual(current_counts["unresolved_reference_occurrences"],
                         coverage["unresolved_reference_occurrences"])

        baseline_coverage = git_json(BASE, "localization/tw-edition/coverage.json")
        baseline_runtime = git_json(BASE, "localization/tw-edition/runtime.json")
        baseline_register = git_json(BASE, REGISTER)
        before = self.batch["counts_before"]
        self.assertEqual(before["core_reviewed_entries"],
                         baseline_coverage["publication_completed_entries"])
        self.assertEqual(before["runtime_items"], len(baseline_runtime["items"]))
        self.assertEqual(before["runtime_sources"], len(baseline_runtime["sources"]))
        self.assertEqual(before["source_registry"], baseline_coverage["registry_sources"])
        self.assertEqual(before["json_files_checked"],
                         baseline_coverage["json_files_checked"])
        self.assertEqual(before["substantive_rechecks"],
                         len(baseline_register["substantive_rechecks"]))
        self.assertEqual(before["reader_copy_cleanups"],
                         len(baseline_register["reader_copy_cleanups"]))

    def test_reader_guidance_is_emergency_first_and_does_not_misstate_frequency(self):
        stroke = self.items["TW-NAV-001"]["body"]
        cardiac = self.items["TW-NAV-002"]["body"]
        self.assertLess(stroke.index("立刻撥打119"), stroke.index("統計背景"))
        self.assertLess(cardiac.index("立即撥打119"), cardiac.index("統計背景"))
        for phrase in ("突然頭暈失衡", "複視", "最後正常時間", "症狀改善也不要取消求援"):
            self.assertIn(phrase, stroke)
        self.assertIn("不要自行餵食、給水或給藥", stroke)
        self.assertIn("不能用死亡數推估個人風險", stroke)
        self.assertIn("死因資料沒有提供與上述警訊同一定義", stroke)
        self.assertNotIn("本次未取得", stroke)
        for phrase in ("立即打119", "開擴音", "再快速確認是否有正常呼吸", "AED", "年中人口"):
            self.assertIn(phrase, cardiac)
        self.assertIn("不是急性心肌梗塞發生率", cardiac)
        self.assertIn("死因資料沒有提供與上述警訊同一定義", cardiac)
        self.assertNotIn("本次未取得", cardiac)
        self.assertNotIn("等5分鐘", cardiac)
        self.assertNotIn("硝酸甘油", cardiac)
        self.assertNotIn("不用急著", cardiac)


if __name__ == "__main__":
    unittest.main()
