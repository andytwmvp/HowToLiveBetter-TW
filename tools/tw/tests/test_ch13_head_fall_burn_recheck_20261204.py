"""第13章跌倒、長者頭傷與燒燙傷三篇歷史再審契約。"""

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
from review_contract import publication_report, validate_runtime


BASELINE = "61006a5767ef06e50caf5dc8e67ef987c79e736e"
MERGED_BASELINE = "d84b331656cd4a22a7797bc94bafec42ebc99028"
BATCH_PATH = "localization/ch13-head-fall-burn-recheck-20261204.json"
SOURCE_BUNDLE_PATH = "localization/tw-edition/sources/ch13-head-fall-burn-recheck-20261204.json"
ITEM_IDS = ("TW-13-010", "TW-13-002", "TW-13-014")


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def read_at(revision, path):
    raw = subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)
    return json.loads(raw)


def bytes_at(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


class Ch13HeadFallBurnRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = read(BATCH_PATH)
        cls.source_bundle = read(SOURCE_BUNDLE_PATH)
        cls.runtime = validate_runtime()
        cls.coverage = read("localization/tw-edition/coverage.json")
        cls.manifest = {row["id"]: row for row in read("localization/manifest.json")["entries"]}
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.register = read("localization/retroactive-review-register-20261019.json")
        cls.baseline_register = read_at(
            BASELINE, "localization/retroactive-review-register-20261019.json"
        )
        cls.baseline_runtime = read_at(BASELINE, "localization/tw-edition/runtime.json")
        cls.baseline_coverage = read_at(BASELINE, "localization/tw-edition/coverage.json")
        cls.merged_baseline_coverage = read_at(
            MERGED_BASELINE, "localization/tw-edition/coverage.json"
        )
        cls.batch_items = {row["id"]: row for row in cls.batch["items"]}
        cls.reviews = {key: read(f"localization/reviews/{key}.json") for key in ITEM_IDS}
        # Historical assertions use the snapshot immediately before a later
        # substantive recheck. The live runtime is separately audited.
        for key in ITEM_IDS:
            later = next((row for row in cls.register["substantive_rechecks"]
                          if row["id"] == key and row["reviewed_at"] > cls.batch["reviewed_at"]), None)
            if later:
                revision = later["prior_revision"]
                cls.items[key] = next(row for row in read_at(revision, "localization/tw-edition/runtime.json")["items"] if row["id"] == key)
                cls.reviews[key] = read_at(revision, f"localization/reviews/{key}.json")
                cls.manifest[key] = next(row for row in read_at(revision, "localization/manifest.json")["entries"] if row["id"] == key)
        cls.rechecks = {
            key: next(
                row for row in cls.register["substantive_rechecks"]
                if row["id"] == key and row["reviewed_at"] == cls.batch["reviewed_at"]
            )
            for key in ITEM_IDS
        }

    def test_progress_and_coverage_reflect_current_repository_data(self):
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASELINE)
        before = self.batch["counts_before"]
        after = self.batch["counts_after"]
        self.assertEqual(before["core_completed"], self.baseline_coverage["publication_completed_entries"])
        self.assertEqual(before["runtime_items"], len(self.baseline_runtime["items"]))
        self.assertEqual(before["runtime_sources"], len(self.baseline_runtime["sources"]))
        self.assertEqual(before["source_registry"], self.baseline_coverage["registry_sources"])
        self.assertEqual(before["json_files_checked"], self.baseline_coverage["json_files_checked"])
        self.assertEqual(
            before["substantive_rechecks"],
            len(self.baseline_register["substantive_rechecks"]),
        )
        self.assertEqual(after["core_completed"], before["core_completed"])
        self.assertEqual(after["runtime_items"], before["runtime_items"])
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + len(self.batch["new_source_ids"]))
        self.assertEqual(after["source_registry"], before["source_registry"] + len(self.batch["new_source_ids"]))
        self.assertEqual(after["json_files_checked"], before["json_files_checked"] + 2)
        self.assertEqual(after["coverage_json_files"], after["json_files_checked"])
        self.assertEqual(after["substantive_rechecks"], before["substantive_rechecks"] + len(ITEM_IDS))
        self.assertEqual(after["core_completed"], self.merged_baseline_coverage["publication_completed_entries"])
        self.assertEqual(after["source_registry"], self.merged_baseline_coverage["registry_sources"])
        self.assertEqual(after["json_files_checked"], self.merged_baseline_coverage["json_files_checked"])
        self.assertEqual(self.coverage, audit_drafts())
        self.assertFalse(self.coverage["publication_ready"])
        self.assertFalse(self.batch["publication_ready"])
        self.assertEqual(
            publication_report()["publication_completed_entries"],
            self.coverage["publication_completed_entries"],
        )

    def test_rechecks_are_append_only_and_hash_linked_to_baseline_and_current_copy(self):
        old_rows = self.baseline_register["substantive_rechecks"]
        current_rows = self.register["substantive_rechecks"]
        self.assertEqual(current_rows[:len(old_rows)], old_rows)
        appended = current_rows[len(old_rows):]
        for item_id in ITEM_IDS:
            record = self.rechecks[item_id]
            item_record = self.batch_items[item_id]
            review = self.reviews[item_id]
            manifest = self.manifest[item_id]
            runtime_item = self.items[item_id]
            body_bytes = runtime_item["body"].encode("utf-8")
            baseline_item = next(row for row in self.baseline_runtime["items"] if row["id"] == item_id)
            baseline_review = bytes_at(BASELINE, f"localization/reviews/{item_id}.json")
            old_body = bytes_at(BASELINE, manifest["target_path"])

            with self.subTest(item=item_id):
                self.assertEqual(record, item_record)
                self.assertEqual(git_history.rewritten_revision(record["prior_revision"]), BASELINE)
                self.assertEqual(record["before_sha256"], sha256(old_body))
                self.assertEqual(record["previous_body"].encode("utf-8"), old_body)
                self.assertEqual(record["prior_review_sha256"], sha256(baseline_review))
                self.assertEqual(record["prior_reviewed_at"], baseline_item["reviewed_at"])
                self.assertEqual(record["prior_review_due_at"], baseline_item["review_due_at"])
                self.assertEqual(record["after_sha256"], sha256(body_bytes))
                self.assertEqual(record["body"].encode("utf-8"), body_bytes)
                self.assertEqual(runtime_item["body"].encode("utf-8"), body_bytes)
                self.assertEqual(review["target_sha256"], record["after_sha256"])
                self.assertEqual(review["source_reviewed_sha256"], record["after_sha256"])
                self.assertEqual(review["source_ids"], record["source_ids"])
                self.assertEqual(runtime_item["source_ids"], review["source_ids"])
                self.assertEqual(manifest["sources"], review["source_ids"])
                self.assertEqual(manifest["verified_at"], self.batch["reviewed_at"])
                self.assertEqual(review["reviewed_at"], self.batch["reviewed_at"])
                self.assertEqual(review["review_due_at"], self.batch["review_due_at"])
                self.assertEqual(record["source_checks"], review["source_checks"])
                self.assertEqual(record["limits"], review["limits"])
                self.assertEqual(record["statistics_assessed"], review["statistics_assessed"])
                self.assertEqual(record["source_bundle_path"], SOURCE_BUNDLE_PATH)
                self.assertEqual(record["source_bundle_sha256"], sha256((ROOT / SOURCE_BUNDLE_PATH).read_bytes()))
                self.assertEqual(record["source_bundle_sha256"], self.batch["source_bundle_sha256"])
                self.assertEqual(record["source_reviewed_sha256"], review["source_reviewed_sha256"])
                self.assertEqual(appended.count(record), 1)
                self.assertTrue(review["professional_review"]["required"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(review["professional_review"]["status"], "pending")
                self.assertNotRegex(body_bytes.decode("utf-8"), r"本批|本次再審|來源實質再核對|PR\s*#|CI\s*(?:通過|成功)|專業審閱仍待")

    def test_source_inventory_and_source_to_claim_links_match(self):
        source_rows = {row[0]: row for row in self.source_bundle["sources"]}
        new_source_ids = set(self.batch["new_source_ids"])
        self.assertEqual(new_source_ids, set(source_rows))
        self.assertEqual(self.batch["updated_source_ids"], [])
        self.assertEqual(git_history.rewritten_revision(self.source_bundle["baseline_main_sha"]), BASELINE)
        self.assertEqual(self.batch["source_bundle_sha256"], sha256((ROOT / SOURCE_BUNDLE_PATH).read_bytes()))
        for item_id in ITEM_IDS:
            runtime_item = self.items[item_id]
            review = self.reviews[item_id]
            check_ids = {row["source_id"] for row in review["source_checks"]}
            self.assertEqual(check_ids, set(runtime_item["source_ids"]))
            article_urls = set(re.findall(r"\]\((https://[^)]+)\)", runtime_item["body"]))
            source_urls = {self.sources[source_id]["url"] for source_id in runtime_item["source_ids"]}
            self.assertEqual(article_urls, source_urls)
            for check in review["source_checks"]:
                with self.subTest(item=item_id, source=check["source_id"]):
                    source_id = check["source_id"]
                    self.assertTrue(check["claim"].strip())
                    self.assertTrue(check["supporting_passage"].strip())
                    self.assertTrue(check["retrieval_method"].strip())
                    self.assertNotEqual(check["claim"], check["supporting_passage"])
                    self.assertGreater(len(check["supporting_passage"].strip()), 20)
                    self.assertEqual(check["url"], self.sources[source_id]["url"])
                    if source_id in new_source_ids:
                        self.assertEqual(check["url"], source_rows[source_id][2])
            for statistic in review["statistics_assessed"]:
                for field in (
                    "kind", "topic", "value", "unit", "period", "scope", "population",
                    "event_definition", "data_type", "source_ids", "accessed_at", "limitations",
                ):
                    self.assertTrue(statistic.get(field), (item_id, field))
                self.assertTrue(set(statistic["source_ids"]) <= set(runtime_item["source_ids"]))

    def test_emergency_actions_and_taiwan_specific_limits_are_preserved(self):
        fall = self.items["TW-13-002"]["body"]
        head = self.items["TW-13-010"]["body"]
        burn = self.items["TW-13-014"]["body"]
        for text in (fall, head):
            self.assertIn("抗凝血藥", text)
            self.assertIn("電腦斷層", text)
            self.assertIn("不要自行停用", text)
        self.assertIn("不能換算成個人發生機率", fall)
        self.assertIn("叫不醒", fall)
        self.assertIn("沒有支撐就站不住時，立即撥119", fall)
        self.assertIn("頭部受傷後若新出現嗜睡", head)
        self.assertIn("不是幾週內的個人機率", head)
        self.assertIn("鼻毛燒焦", burn)
        self.assertIn("不要進入濃煙或化學品汙染區救人", burn)
        self.assertIn("需要立即就醫不等於每種情況都必須叫救護車", burn)
        self.assertIn("10至25°C", burn)
        self.assertIn("不要用冰塊或冰水", burn)
        self.assertIn("大面積燙傷或年紀很小的幼兒", burn)
        # This test checks the snapshot before the 2026-12-30 correction.
        # The current chemical-specific actions are checked separately.
        self.assertIn("乾燥的生石灰、濃硫酸或苯酚", burn)
        self.assertIn("高壓電、掉落電線", burn)
        self.assertIn("未確認電源已切斷前不要碰觸傷者", burn)
        self.assertIn("763.0例", burn)
        self.assertIn("不能代表目前年度或個人發生機率", burn)
        burn_review = self.reviews["TW-13-014"]
        self.assertIn("burn_vghtpe_chemical_727_2026", burn_review["source_ids"])
        self.assertIn("burn_electric_nhi_2026", burn_review["source_ids"])


if __name__ == "__main__":
    unittest.main()
