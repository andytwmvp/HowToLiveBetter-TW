"""TW-13-018 電氣安全與台灣職災死亡統計再審契約。"""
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
from review_contract import validate_runtime
from retroactive_audit import (
    _history_register_revision_index,
    _register_record_signature,
    _reader_fields_sha256,
    validate_reader_copy_cleanup_history,
    validate_recheck_history,
)


BASE = "4b0c522054bcd2010b88eb486b8cb4d9b69be04f"
DATE = "2026-11-29"
DUE = "2027-02-28"
ITEM_ID = "TW-13-018"
BODY_PATH = "locales/zh-TW/book/ch13/TW-13-018.md"
REVIEW_PATH = f"localization/reviews/{ITEM_ID}.json"
RUNTIME_PATH = "localization/tw-edition/runtime.json"
MANIFEST_PATH = "localization/manifest.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
BATCH_PATH = "localization/ch13-electric-fatality-recheck-20261129.json"
BUNDLE_PATH = "localization/tw-edition/sources/ch13-electric-fatality-recheck-20261129.json"
TAIPOWER_SOURCE_ID = "ch13_electric_taipower_service_typhoon"
NFA_SOURCE_ID = "ch13_electric_nfa_training_safety"
OSHA_SOURCE_ID = "osha_2026q3_electrocution_fatalities"
NEW_SOURCE_IDS = [TAIPOWER_SOURCE_ID, NFA_SOURCE_ID, OSHA_SOURCE_ID]


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def digest_json(value):
    return digest(json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8"))


class Chapter13ElectricFatalityRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = {
            item["id"]: item for item in read_json(MANIFEST_PATH)["entries"]
        }
        cls.review = read_json(REVIEW_PATH)
        cls.register = read_json(REGISTER_PATH)
        cls.batch = read_json(BATCH_PATH)
        cls.row = cls.batch["items"][0]
        cls.bundle = read_json(BUNDLE_PATH)
        cls.coverage = read_json("localization/tw-edition/coverage.json")
        cls.baseline_runtime = json.loads(git_bytes(BASE, RUNTIME_PATH))
        cls.baseline_item = next(
            item for item in cls.baseline_runtime["items"] if item["id"] == ITEM_ID
        )
        cls.baseline_sources = {
            source["id"]: source for source in cls.baseline_runtime["sources"]
        }
        cls.baseline_review_bytes = git_bytes(BASE, REVIEW_PATH)
        cls.baseline_review = json.loads(cls.baseline_review_bytes)
        cls.baseline_manifest = {
            item["id"]: item
            for item in json.loads(git_bytes(BASE, MANIFEST_PATH))["entries"]
        }
        cls.baseline_register = json.loads(git_bytes(BASE, REGISTER_PATH))
        cls.baseline_coverage = json.loads(
            git_bytes(BASE, "localization/tw-edition/coverage.json")
        )
        cls.body_bytes = (ROOT / BODY_PATH).read_bytes()
        cls.body = cls.body_bytes.decode("utf-8")
        cls.live_item = cls.items[ITEM_ID]
        later = next((r for r in cls.register["substantive_rechecks"]
                      if r["id"] == ITEM_ID and r["reviewed_at"] > DATE), None)
        cls.snapshot_revision = later["prior_revision"] if later else None
        if cls.snapshot_revision:
            runtime = json.loads(git_bytes(cls.snapshot_revision, RUNTIME_PATH))
            cls.items[ITEM_ID] = next(i for i in runtime["items"] if i["id"] == ITEM_ID)
            cls.review = json.loads(git_bytes(cls.snapshot_revision, REVIEW_PATH))
            cls.manifest[ITEM_ID] = next(i for i in json.loads(git_bytes(cls.snapshot_revision, MANIFEST_PATH))["entries"] if i["id"] == ITEM_ID)
            cls.body_bytes = git_bytes(cls.snapshot_revision, BODY_PATH)
            cls.body = cls.body_bytes.decode("utf-8")

    def test_recheck_is_append_only_and_hashes_all_current_reader_data(self):
        item = self.items[ITEM_ID]
        manifest_item = self.manifest[ITEM_ID]
        row = self.row

        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual((self.batch["reviewed_at"], self.batch["review_due_at"]), (DATE, DUE))
        self.assertEqual(self.batch["items"], [row])
        self.assertEqual(git_history.rewritten_revision(row["prior_revision"]), BASE)
        self.assertEqual(row["before_sha256"], digest(git_bytes(BASE, BODY_PATH)))
        self.assertEqual(row["previous_body"], self.baseline_item["body"])
        self.assertEqual(row["prior_review_sha256"], digest(self.baseline_review_bytes))
        self.assertEqual(row["prior_reviewed_at"], self.baseline_review["reviewed_at"])
        self.assertEqual(row["after_sha256"], digest(self.body_bytes))
        self.assertEqual(row["body"], self.body)
        self.assertEqual(item["body"], self.body)
        self.assertEqual(self.review["target_sha256"], digest(self.body_bytes))
        self.assertEqual(self.review["source_reviewed_sha256"], digest(self.body_bytes))
        self.assertEqual(self.review["source_checks"], row["source_checks"])
        active_cleanup = next((cleanup for cleanup in reversed(self.register["reader_copy_cleanups"])
                              if cleanup.get("id") == ITEM_ID
                              and cleanup.get("after_sha256") == digest(self.body_bytes)
                              and cleanup.get("after_reader_sha256") == _reader_fields_sha256(item)), None)
        self.assertIsNotNone(active_cleanup)
        validate_reader_copy_cleanup_history(ROOT, active_cleanup, item, snapshot_revision=self.snapshot_revision)
        self.assertEqual(self.review["prior_review_sha256"], digest(self.baseline_review_bytes))
        self.assertEqual(self.review["reviewed_at"], DATE)
        self.assertEqual(self.review["review_due_at"], DUE)
        self.assertEqual(item["reviewed_at"], DATE)
        self.assertEqual(item["review_due_at"], DUE)
        self.assertEqual(manifest_item["verified_at"], DATE)
        self.assertEqual(manifest_item["sources"], item["source_ids"])
        self.assertEqual(
            item["source_ids"],
            [TAIPOWER_SOURCE_ID, NFA_SOURCE_ID, *self.baseline_item["source_ids"][2:], OSHA_SOURCE_ID],
        )
        self.assertEqual(row["source_ids"], item["source_ids"])
        self.assertEqual(row["new_source_ids"], NEW_SOURCE_IDS)
        self.assertEqual(row["added_to_item_source_ids"], NEW_SOURCE_IDS)
        self.assertEqual(row["retired_sources"], self.review["retired_sources"])
        self.assertEqual(
            [source["id"] for source in row["retired_sources"]],
            ["ch13_electric_taipower_typhoon", "ch13_electric_nfa_safety"],
        )
        self.assertEqual(row["status"], "ai_source_rechecked_professional_pending")
        self.assertEqual(row["review_path"], REVIEW_PATH)
        self.assertEqual(row["source_bundle_path"], BUNDLE_PATH)
        self.assertEqual(row["source_bundle_sha256"], digest((ROOT / BUNDLE_PATH).read_bytes()))
        self.assertEqual(self.review["source_bundle_sha256"], row["source_bundle_sha256"])
        history_row = next(
            registered for registered in self.register["substantive_rechecks"]
            if registered == row
        )
        self.assertIn(history_row, self.register["substantive_rechecks"])
        history_revision = _history_register_revision_index(
            ROOT, subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        ).get(_register_record_signature("substantive_rechecks", history_row))
        self.assertIsNotNone(history_revision)
        self.assertEqual(row["review_sha256"], digest(git_bytes(history_revision, REVIEW_PATH)))
        self.assertEqual(
            self.register["substantive_rechecks"][:len(self.baseline_register["substantive_rechecks"])],
            self.baseline_register["substantive_rechecks"],
        )
        from retroactive_audit import assert_preserved_or_rechecked
        assert_preserved_or_rechecked(self, item, self.live_item)
        validate_recheck_history(ROOT, next(r for r in reversed(self.register["substantive_rechecks"]) if r["id"] == ITEM_ID), self.live_item)

    def test_official_statistics_keep_their_population_and_denominator_limits(self):
        fatality, general_frequency = self.row["statistics_assessed"]
        self.assertEqual(fatality["kind"], "administrative_fatality_case_count")
        self.assertEqual(fatality["value"], 12)
        self.assertEqual(fatality["unit"], "人")
        self.assertEqual(fatality["period"], "2026-01-01至2026-09-30")
        self.assertEqual(fatality["scope"], "台灣全國")
        self.assertEqual(fatality["numerator"], 12)
        self.assertIsNone(fatality["denominator"])
        self.assertEqual(fatality["source_ids"], [OSHA_SOURCE_ID])
        self.assertEqual(fatality["industry_breakdown"], {"營造業": 6, "製造業": 3})
        self.assertEqual(
            [row["value"] for row in fatality["same_period_comparators"]], [11, 16]
        )
        self.assertIn("重大職災死亡案件", fatality["population"])
        self.assertIn("沒有工作者或工時分母", fatality["limitations"])
        self.assertIn("不能換算", fatality["limitations"])
        self.assertEqual(general_frequency["kind"], "frequency_not_estimated")
        self.assertEqual(general_frequency["source_ids"], [OSHA_SOURCE_ID])
        self.assertIsNone(general_frequency["value"])
        self.assertIsNone(general_frequency["numerator"])
        self.assertIsNone(general_frequency["denominator"])
        self.assertIn("無法估算", general_frequency["limitations"])
        self.assertIn("12人", self.body)
        self.assertIn("2025年及2024年同期分別為11人和16人", self.body)
        self.assertIn("不能換算個人發生率", self.body)

    def test_sources_and_reader_safety_match_current_taiwan_guidance(self):
        item = self.items[ITEM_ID]
        check_urls = {check["url"] for check in self.review["source_checks"]}
        body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", self.body))
        runtime_urls = {self.sources[source_id]["url"] for source_id in item["source_ids"]}
        self.assertEqual(body_urls, runtime_urls)
        self.assertEqual(check_urls, runtime_urls)
        self.assertEqual(len(self.review["source_checks"]), len(item["source_ids"]))
        self.assertIn("service.taipower.com.tw/branch/files", self.sources[TAIPOWER_SOURCE_ID]["url"])
        self.assertIn("觸電救援安全指導原則", self.sources[NFA_SOURCE_ID]["title"])
        self.assertIn("受訓救災人員", self.sources[NFA_SOURCE_ID]["supports"])
        self.assertIn("先警告旁人遠離並撥119", self.body)
        self.assertIn("將電線一律視為仍帶電", self.body)
        self.assertIn("確認電源已安全隔離後才能接近", self.body)
        self.assertIn("1911", self.body)
        self.assertNotRegex(item["limits"], r"本次|本批|AI|專業審閱仍待")
        self.assertEqual(item["limits"], self.review["limits"][0])
        self.assertFalse(self.batch["professional_review"]["obtained"])
        self.assertTrue(self.batch["professional_review"]["required"])

    def test_existing_source_updates_and_live_coverage_are_accounted_for(self):
        source = self.sources[OSHA_SOURCE_ID]
        self.assertEqual(
            self.bundle["sources"],
            [
                [source_id, self.sources[source_id]["title"], self.sources[source_id]["url"], self.sources[source_id]["supports"]]
                for source_id in NEW_SOURCE_IDS
            ],
        )
        self.assertEqual(self.batch["new_source_ids"], NEW_SOURCE_IDS)
        self.assertEqual(
            {row["id"] for row in self.bundle["updated_sources"]},
            set(self.batch["updated_source_ids"]),
        )
        self.assertEqual(self.batch["updated_source_ids"], [])
        for source_id in (
            "ch13_electric_taipower_typhoon",
            "ch13_electric_nfa_safety",
            "osha_2026q3_fatality_stats_methodology",
        ):
            self.assertEqual(self.sources[source_id], self.baseline_sources[source_id])
        self.assertIn("附表2", source["supports"])
        self.assertIn("重大職災死亡案件數", source["scope_note"])
        for update in self.bundle["updated_sources"]:
            prior = self.baseline_sources[update["id"]]
            current = self.sources[update["id"]]
            self.assertEqual(update["prior_sha256"], digest_json(prior))
            self.assertEqual(update["updated_sha256"], digest_json(current))
        before = self.batch["counts_before"]
        after = self.batch["counts_after"]
        self.assertEqual(before["json_files_checked"], self.baseline_coverage["json_files_checked"])
        self.assertEqual(after["json_files_checked"], before["json_files_checked"] + 2)
        self.assertEqual(after["source_registry"], before["source_registry"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["core_completed"], before["core_completed"])
        self.assertEqual(after["substantive_rechecks"], before["substantive_rechecks"] + 1)
        # This batch snapshot records the count immediately after its own two
        # JSON files were added. Later append-only batches may increase the
        # live count, so require that it has not regressed below this snapshot;
        # the live audit below verifies the exact current count.
        self.assertGreaterEqual(
            self.coverage["json_files_checked"], after["json_files_checked"]
        )
        self.assertGreaterEqual(
            self.coverage["registry_sources"], after["source_registry"]
        )
        self.assertEqual(self.coverage["publication_ready"], False)
        live_audit = audit_drafts()
        self.assertEqual(live_audit["json_files_checked"], self.coverage["json_files_checked"])
        self.assertEqual(live_audit["registry_sources"], self.coverage["registry_sources"])


if __name__ == "__main__":
    unittest.main()
