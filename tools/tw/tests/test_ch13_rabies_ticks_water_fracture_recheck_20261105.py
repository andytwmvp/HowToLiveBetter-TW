"""第13章動物暴露、蜱蟲、飲水與骨折再審契約。"""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from review_contract import ROOT
from retroactive_audit import documented_revision


BASE = "4a5b4b8220db883e2738247c0c3092c6351fcc03"
SNAPSHOT = "8bdb9e3d70e6486b21e0f45dc0b5d439f95ebb01"
BATCH = "localization/ch13-rabies-ticks-water-fracture-recheck-20261105.json"
SOURCE_INDEX = "localization/tw-edition/sources/ch13-rabies-ticks-water-fracture-recheck-20261105.json"
IDS = ("TW-13-013", "TW-13-034", "TW-13-035", "TW-13-041")


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def json_at(revision, path):
    return json.loads(git_bytes(revision, path).decode("utf-8"))


class Chapter13RabiesTicksWaterFractureRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = json_at(SNAPSHOT, "localization/tw-edition/runtime.json")
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.live_runtime = read_json("localization/tw-edition/runtime.json")
        cls.live_sources = {source["id"]: source for source in cls.live_runtime["sources"]}
        cls.manifest = {item["id"]: item for item in json_at(SNAPSHOT, "localization/manifest.json")["entries"]}
        cls.reviews = {key: json_at(SNAPSHOT, f"localization/reviews/{key}.json") for key in IDS}
        cls.register = json_at(SNAPSHOT, "localization/retroactive-review-register-20261019.json")
        cls.live_register = read_json("localization/retroactive-review-register-20261019.json")
        cls.batch = json_at(SNAPSHOT, BATCH)
        cls.batch_items = {item["id"]: item for item in cls.batch["items"]}
        cls.source_index = json_at(SNAPSHOT, SOURCE_INDEX)
        cls.coverage = json_at(SNAPSHOT, "localization/tw-edition/coverage.json")
        cls.base_runtime = json_at(BASE, "localization/tw-edition/runtime.json")

    def test_four_historical_rechecks_match_the_immutable_snapshot(self):
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(self.batch["reviewed_at"], "2026-11-05")
        self.assertEqual(self.batch["review_due_at"], "2027-02-05")
        self.assertEqual(set(self.batch_items), set(IDS))
        self.assertTrue(self.batch["professional_review"]["required"])
        self.assertFalse(self.batch["professional_review"]["obtained"])

        for key in IDS:
            with self.subTest(item_id=key):
                item = self.items[key]
                record = self.batch_items[key]
                review = self.reviews[key]
                body_path = item["target_path"]
                body_bytes = git_bytes(SNAPSHOT, body_path)
                body_sha = hashlib.sha256(body_bytes).hexdigest()
                history = [row for row in self.register["substantive_rechecks"]
                           if row["id"] == key and row["reviewed_at"] == "2026-11-05"]
                self.assertEqual(len(history), 1)
                self.assertEqual(history[0], record)
                self.assertEqual(record["status"], "ai_source_rechecked_professional_pending")
                self.assertEqual(git_history.rewritten_revision(record["prior_revision"]), BASE)
                self.assertEqual(body_bytes.decode("utf-8"), item["body"])
                self.assertEqual(record["after_sha256"], body_sha)
                self.assertEqual(body_sha, review["target_sha256"])
                self.assertEqual(body_sha, review["source_reviewed_sha256"])
                self.assertEqual(review["source_checks"], record["source_checks"])
                self.assertEqual(self.manifest[key]["sources"], item["source_ids"])
                self.assertEqual(self.manifest[key]["status"], "verified")
                self.assertEqual(item["reviewed_at"], "2026-11-05")
                self.assertEqual(item["review_due_at"], "2027-02-05")

                urls = {self.sources[sid]["url"] for sid in item["source_ids"]}
                self.assertEqual(set(re.findall(r"\]\((https?://[^)]+)\)", item["body"])), urls)
                self.assertEqual({check["url"] for check in review["source_checks"]}, urls)
                self.assertNotRegex(item["body"], r"(?:批次摘要|AI輔助|內部審查|本次.{0,12}(?:AI|審查|再審|核對))")
                self.assertTrue(record["statistics_assessed"])
                for statistic in record["statistics_assessed"]:
                    for field in ("period", "geographic_scope", "population", "numerator",
                                  "denominator", "event_definition", "data_type", "accessed_at",
                                  "limitations"):
                        self.assertTrue(statistic[field], f"{key}: missing statistics field {field}")
                prior_body = git_bytes(BASE, body_path)
                prior_review = git_bytes(BASE, f"localization/reviews/{key}.json")
                self.assertEqual(record["before_sha256"], hashlib.sha256(prior_body).hexdigest())
                self.assertEqual(record["previous_body"].encode("utf-8"), prior_body)
                self.assertEqual(record["prior_review_sha256"], hashlib.sha256(prior_review).hexdigest())
                prior_item = next(row for row in self.base_runtime["items"] if row["id"] == key)
                self.assertTrue(documented_revision(prior_item, item, record))

        for field in ("substantive_rechecks", "draft_substantive_rechecks", "reader_copy_cleanups"):
            self.assertEqual(
                self.live_register[field][:len(self.register[field])],
                self.register[field],
                f"current register rewrote historical {field}",
            )

    def test_retired_sources_keep_baseline_objects_and_prior_hashes(self):
        base_sources = {source["id"]: source for source in self.base_runtime["sources"]}
        for key, record in self.batch_items.items():
            old_ids = record["previous_source_ids"]
            retired = {row["id"]: row for row in record["retired_sources"]}
            retained = [source_id for source_id in old_ids if source_id not in retired]
            self.assertEqual([source_id for source_id in record["source_ids"] if source_id in retained], retained)
            self.assertEqual(set(old_ids) - set(record["source_ids"]), set(retired))
            for source_id, row in retired.items():
                self.assertEqual(self.sources[source_id], base_sources[source_id])
                self.assertEqual(self.live_sources[source_id], base_sources[source_id])
                self.assertEqual(row["prior_source_sha256"], hashlib.sha256(
                    json.dumps(base_sources[source_id], ensure_ascii=False, sort_keys=True).encode("utf-8")
                ).hexdigest())

    def test_taiwan_safety_and_frequency_boundaries_are_in_reader_copy(self):
        rabies = self.items["TW-13-013"]["body"]
        ticks = self.items["TW-13-034"]["body"]
        water = self.items["TW-13-035"]["body"]
        fracture = self.items["TW-13-041"]["body"]
        self.assertIn("0800-761-590", rabies)
        # This test is bound to the 2026-11-05 historical snapshot; newer live
        # surveillance belongs to the later 2026-12-07 recheck tests.
        self.assertIn("2026年1至10月共檢驗1,332件動物檢體", rabies)
        self.assertIn("46件陽性", rabies)
        self.assertIn("同期食肉目野生動物咬人通報7件", rabies)
        self.assertIn("不是7名人類感染者", rabies)
        self.assertIn("2026年累計1例", ticks)
        self.assertIn("蜱蟲主要活動季節為4至10月", ticks)
        self.assertIn("不能推算個人感染機率", ticks)
        self.assertIn("沒有列出全部調查件數", water)
        self.assertIn("煮沸、消毒錠和一般濾水器都不能保證安全", water)
        self.assertIn("超過6,500英尺", water)
        self.assertIn("冰敷不是疑似骨折的必要急救步驟", fracture)
        self.assertIn("末端發白發紫或冰冷", fracture)

    def test_new_sources_and_coverage_are_recorded_without_claiming_ready(self):
        source_rows = self.source_index["sources"]
        coverage = self.coverage
        self.assertEqual({row[0] for row in source_rows}, set(self.batch["new_source_ids"]))
        for row in source_rows:
            self.assertEqual(row, [self.sources[row[0]]["id"], self.sources[row[0]]["title"],
                                   self.sources[row[0]]["url"], self.sources[row[0]]["supports"]])
        after = self.batch["counts_after"]
        baseline_coverage = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/coverage.json"], cwd=ROOT, text=True
        ))
        self.assertEqual(after["core_reviewed"], baseline_coverage["publication_completed_entries"])
        self.assertEqual(coverage["core_reviewed_entries"], after["core_reviewed"])
        self.assertEqual(after["runtime_items"], self.batch["counts_before"]["runtime_items"])
        self.assertEqual(after["runtime_items"], len(self.base_runtime["items"]))
        self.assertEqual(len(self.runtime["items"]), after["runtime_items"])
        self.assertEqual(len(self.runtime["sources"]), after["runtime_sources"])
        self.assertEqual(coverage["registry_sources"], after["source_registry"])
        self.assertEqual(coverage["json_files_checked"], after["json_files_checked"])
        self.assertEqual(len(self.register["substantive_rechecks"]), after["substantive_rechecks"])
        self.assertFalse(coverage["publication_ready"])


if __name__ == "__main__":
    unittest.main()
