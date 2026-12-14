"""第13章高溫急救與戶外作業法規再審的資料連結及歷史契約。"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from review_contract import ROOT, validate_runtime


BASELINE = "46129d9d4f222fb43b350be410e502fd423a9799"
BATCH_PATH = "localization/ch13-heat-workplace-recheck-20261130.json"
SOURCE_PATH = "localization/tw-edition/sources/ch13-heat-workplace-recheck-20261130.json"
ITEM_ID = "TW-13-023"


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def read_at_commit(commit, path):
    return json.loads(
        subprocess.check_output(
            ["git", "show", f"{commit}:{path}"], cwd=ROOT, text=True
        )
    )


class Chapter13HeatWorkplaceRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.runtime_items = {item["id"]: item for item in cls.runtime["items"]}
        cls.runtime_sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.batch = read_json(BATCH_PATH)
        cls.record = next(
            item for item in cls.batch["items"] if item["id"] == ITEM_ID
        )
        cls.source_bundle = read_json(SOURCE_PATH)
        cls.register = read_json("localization/retroactive-review-register-20261019.json")
        cls.coverage = read_json("localization/tw-edition/coverage.json")

    def test_recheck_preserves_before_after_hashes_and_appends_history(self):
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASELINE)
        self.assertEqual(self.record["reviewed_at"], "2026-11-30")
        self.assertEqual(self.record["review_due_at"], "2027-02-28")
        self.assertEqual(self.record["status"], "ai_source_rechecked_professional_pending")
        self.assertTrue(self.batch["professional_review"]["required"])
        self.assertFalse(self.batch["professional_review"]["obtained"])

        old_item = next(
            item for item in read_at_commit(BASELINE, "localization/tw-edition/runtime.json")["items"]
            if item["id"] == ITEM_ID
        )
        old_body = subprocess.check_output(
            ["git", "show", f"{BASELINE}:{old_item['target_path']}"], cwd=ROOT
        )
        self.assertEqual(
            self.record["before_sha256"], hashlib.sha256(old_body).hexdigest()
        )
        body = self.record["body"].encode("utf-8")
        body_sha = hashlib.sha256(body).hexdigest()
        self.assertEqual(self.record["after_sha256"], body_sha)
        self.assertEqual(self.record["source_reviewed_sha256"], body_sha)
        self.assertIn(self.record, self.register["substantive_rechecks"])
        same_day = [
            row for row in self.register["substantive_rechecks"]
            if row["id"] == ITEM_ID and row["reviewed_at"] == "2026-11-30"
        ]
        self.assertEqual(same_day, [self.record])

        # Later reviews may update the live body and review file. Compare them
        # with this record only while this remains the active review.
        current = self.runtime_items[ITEM_ID]
        live_review = read_json(f"localization/reviews/{ITEM_ID}.json")
        if live_review["reviewed_at"] == self.record["reviewed_at"]:
            self.assertEqual(current["body"], self.record["body"])
            self.assertEqual(live_review["target_sha256"], body_sha)
            self.assertEqual(
                self.record["review_sha256"],
                hashlib.sha256((ROOT / f"localization/reviews/{ITEM_ID}.json").read_bytes()).hexdigest(),
            )
            self.assertIn(current["limits"], self.record["limits"])

    def test_new_sources_are_in_runtime_and_source_registry(self):
        rows = self.source_bundle["sources"]
        row_by_id = {row[0]: row for row in rows}
        self.assertEqual(set(row_by_id), set(self.batch["new_source_ids"]))
        self.assertEqual(
            self.source_bundle["baseline_main_sha"], self.batch["baseline_main_sha"]
        )
        self.assertEqual(
            hashlib.sha256((ROOT / SOURCE_PATH).read_bytes()).hexdigest(),
            self.record["source_bundle_sha256"],
        )

        for source_id, title, url, supports in rows:
            with self.subTest(source_id=source_id):
                source = self.runtime_sources[source_id]
                self.assertEqual(
                    [source["id"], source["title"], source["url"], source["supports"]],
                    [source_id, title, url, supports],
                )
                self.assertIn(source_id, self.record["source_ids"])

        checks = {row["source_id"]: row for row in self.record["source_checks"]}
        self.assertEqual(set(checks), set(self.record["source_ids"]))
        self.assertEqual(
            {check["url"] for check in checks.values()},
            {self.runtime_sources[source_id]["url"] for source_id in self.record["source_ids"]},
        )

    def test_law_frequency_and_reader_actions_keep_their_scope(self):
        body = self.record["body"]
        self.assertIn("第303條之1", body)
        self.assertIn("風險達第4級以上", body)
        self.assertIn("作業時間短暫或現場確實難以設置，且已採取第324條之6措施", body)
        self.assertIn("第326條之1", body)
        self.assertIn("意識改變、昏倒或抽搐時", body)
        self.assertIn("撥119", body)
        self.assertIn("[職業安全與健康指引]", body)

        law = self.record["legal_temporal_checks"][0]
        self.assertEqual(law["announced_at"], "2024-08-01")
        self.assertEqual(law["effective_at"], "2024-08-01")
        self.assertEqual(law["checked_at"], "2026-11-30")
        self.assertEqual(law["status"], "current")

        stats = self.record["statistics_assessed"]
        heat_visits = [row for row in stats if row["kind"] == "monitored_medical_visits"]
        self.assertEqual([row["value"] for row in heat_visits], [3942, 3496, 2919])
        self.assertTrue(all(row["denominator"] is None for row in heat_visits))
        fatalities = [
            row for row in stats if row["kind"] == "occupational_fatalities_by_hazard_class"
        ]
        self.assertEqual([(row["period"], row["value"]) for row in fatalities], [
            ("2025-01-01至2025-12-31（民國114年）", 4),
            ("2024-01-01至2024-12-31（民國113年）", 0),
        ])
        self.assertTrue(all(row["denominator"] is None for row in fatalities))
        self.assertTrue(all("同時包含高溫與低溫" in row["event_definition"] for row in fatalities))
        self.assertIn("不是全國病例總數、個案發生率或個人風險", body)
        self.assertIn("沒有工作者人數或曝險工時分母", body)

    def test_batch_counts_are_derived_from_the_declared_baseline(self):
        baseline_runtime = read_at_commit(BASELINE, "localization/tw-edition/runtime.json")
        baseline_coverage = read_at_commit(BASELINE, "localization/tw-edition/coverage.json")
        baseline_register = read_at_commit(
            BASELINE, "localization/retroactive-review-register-20261019.json"
        )
        before = self.batch["counts_before"]
        after = self.batch["counts_after"]

        self.assertEqual(before["runtime_items"], len(baseline_runtime["items"]))
        self.assertEqual(before["runtime_sources"], len(baseline_runtime["sources"]))
        self.assertEqual(before["source_registry"], baseline_coverage["registry_sources"])
        self.assertEqual(before["json_files_checked"], baseline_coverage["json_files_checked"])
        self.assertEqual(before["substantive_rechecks"], len(baseline_register["substantive_rechecks"]))
        self.assertEqual(after["runtime_items"], before["runtime_items"])
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + 5)
        self.assertEqual(after["source_registry"], before["source_registry"] + 5)
        self.assertEqual(after["json_files_checked"], before["json_files_checked"] + 2)
        self.assertEqual(after["coverage_json_files"], after["json_files_checked"])
        self.assertEqual(after["substantive_rechecks"], before["substantive_rechecks"] + 1)
        self.assertFalse(after["publication_ready"])
        self.assertGreaterEqual(self.coverage["registry_sources"], after["source_registry"])
        self.assertGreaterEqual(self.coverage["json_files_checked"], after["json_files_checked"])
        self.assertFalse(self.coverage["publication_ready"])


if __name__ == "__main__":
    unittest.main()
