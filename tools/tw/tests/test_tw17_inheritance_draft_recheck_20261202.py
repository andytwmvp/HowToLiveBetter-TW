"""TW-17-002 遺囑與繼承編草案的歷史再審契約。"""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history

from retroactive_audit import normalize_reader_item_v5, validate_recheck_history
from review_contract import ROOT, validate_runtime


BASE = "64d383ed7aba89af187ed9e5f2918b11a435c07b"
ITEM_ID = "TW-17-002"
BATCH_PATH = "localization/ch17-inheritance-draft-recheck-20261202.json"
BUNDLE_PATH = "localization/tw-edition/sources/ch17-inheritance-draft-recheck-20261202.json"
NEW_SOURCE_IDS = {
    "ch17_inheritance_draft_ey_20261119",
    "ch17_inheritance_draft_schedule_20261119",
}
RETIRED_ITEM_SOURCE_IDS = {
    "ch17_civil",
    "ch17_will_effective_taichung_20260930",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def sha256(value):
    if isinstance(value, str):
        value = value.encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def git_json(path):
    return json.loads(subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT))


class TW17InheritanceDraftRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.item = cls.items[ITEM_ID]
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = {entry["id"]: entry for entry in read_json("localization/manifest.json")["entries"]}
        cls.review = read_json(f"localization/reviews/{ITEM_ID}.json")
        cls.register = read_json("localization/retroactive-review-register-20261019.json")
        cls.batch = read_json(BATCH_PATH)
        cls.bundle = read_json(BUNDLE_PATH)
        cls.coverage = read_json("localization/tw-edition/coverage.json")
        cls.record = next(
            row for row in cls.register["substantive_rechecks"]
            if row["id"] == ITEM_ID and row["reviewed_at"] == "2026-12-02"
        )
        cls.item_records = [
            row for row in cls.register["substantive_rechecks"] if row["id"] == ITEM_ID
        ]
        cls.latest_record = cls.item_records[-1]
        cls.body = (ROOT / cls.item["target_path"]).read_text(encoding="utf-8")
        cls.body_sha = sha256(cls.body)
        cls.base_runtime = git_json("localization/tw-edition/runtime.json")
        cls.base_item = next(item for item in cls.base_runtime["items"] if item["id"] == ITEM_ID)
        cls.base_register = git_json("localization/retroactive-review-register-20261019.json")
        cls.base_review_raw = subprocess.check_output(
            ["git", "show", f"{BASE}:localization/reviews/{ITEM_ID}.json"], cwd=ROOT
        )

    def test_body_runtime_manifest_review_and_hash_are_aligned(self):
        self.assertEqual(self.item["body"], self.body)
        self.assertEqual(self.item["source_ids"], self.manifest[ITEM_ID]["sources"])
        self.assertEqual(self.item["reviewed_at"], self.review["reviewed_at"])
        self.assertEqual(self.item["review_due_at"], self.review["review_due_at"])
        self.assertEqual(self.manifest[ITEM_ID]["verified_at"], self.review["reviewed_at"])
        self.assertEqual(self.manifest[ITEM_ID]["status"], "verified")
        self.assertEqual(self.review["target_sha256"], self.body_sha)
        self.assertEqual(self.review["source_reviewed_sha256"], self.body_sha)
        self.assertEqual(self.latest_record["after_sha256"], self.body_sha)
        self.assertEqual(self.review["source_checks"], self.latest_record["source_checks"])
        self.assertEqual(self.review["reviewed_at"], self.latest_record["reviewed_at"])
        self.assertEqual(self.review["review_due_at"], self.latest_record["review_due_at"])
        body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", self.body))
        source_urls = {self.sources[source_id]["url"] for source_id in self.item["source_ids"]}
        review_urls = {source["url"] for source in self.review["source_checks"]}
        self.assertEqual(body_urls, source_urls)
        self.assertEqual(review_urls, source_urls)
        self.assertNotIn("https://www.legal.taichung.gov.tw/30340/23515/3380659", body_urls)
        self.assertNotRegex(self.body, r"(?:批次摘要|AI審查|尚待專業審閱|CI通過|PR\s*#\d+)")

    def test_new_sources_match_bundle_and_old_global_sources_are_unchanged(self):
        old_sources = {source["id"]: source for source in self.base_runtime["sources"]}
        current_old_sources = [source for source in self.runtime["sources"] if source["id"] in old_sources]
        self.assertEqual(current_old_sources, self.base_runtime["sources"])
        bundle_rows = {row[0]: row for row in self.bundle["sources"]}
        self.assertEqual(set(bundle_rows), NEW_SOURCE_IDS)
        self.assertEqual(set(self.record["new_source_ids"]), NEW_SOURCE_IDS)
        for source_id in NEW_SOURCE_IDS:
            source = self.sources[source_id]
            self.assertEqual(
                bundle_rows[source_id],
                [source["id"], source["title"], source["url"], source["supports"]],
            )
        self.assertEqual(set(self.record["source_ids"]) - set(self.record["previous_source_ids"]), NEW_SOURCE_IDS)
        self.assertEqual(
            set(self.record["previous_source_ids"]) - set(self.record["source_ids"]),
            RETIRED_ITEM_SOURCE_IDS,
        )
        self.assertTrue(set(self.record["source_ids"]).issubset(self.sources))
        retired = {row["id"]: row for row in self.record["retired_sources"]}
        self.assertEqual(set(retired), RETIRED_ITEM_SOURCE_IDS)
        for source_id, entry in retired.items():
            old = old_sources[source_id]
            expected_hash = sha256(json.dumps(old, ensure_ascii=False, sort_keys=True).encode("utf-8"))
            self.assertEqual(entry["prior_source_sha256"], expected_hash)
            self.assertEqual(self.sources[source_id], old)
            self.assertTrue(entry["replacement_ids"])

    def test_substantive_history_is_append_only_and_connects_to_exact_base(self):
        old_rows = self.base_register["substantive_rechecks"]
        current_rows = self.register["substantive_rechecks"]
        self.assertEqual(current_rows[:len(old_rows)], old_rows)
        self.assertEqual(sum(row == self.record for row in current_rows), 1)
        self.assertGreaterEqual(len(current_rows), len(old_rows) + 1)
        self.assertEqual(git_history.rewritten_revision(self.record["prior_revision"]), BASE)
        self.assertEqual(self.record["prior_review_sha256"], sha256(self.base_review_raw))
        self.assertEqual(self.record["before_sha256"], sha256(self.base_item["body"]))
        self.assertEqual(self.record["prior_source_reviewed_sha256"], "ee288c4e3bccaacb5f1eb6a648e2fcefe3d789b0437949d96b00e7bc8a03e9f5")
        self.assertEqual(self.record["status"], "ai_source_rechecked_professional_pending")
        self.assertEqual(self.record["reviewed_at"], "2026-12-02")
        self.assertEqual(self.record["review_due_at"], "2027-01-02")
        validate_recheck_history(ROOT, self.latest_record, self.item)

    def test_current_law_and_proposed_changes_are_separated(self):
        self.assertIn("2026-08-17公布", self.body)
        self.assertIn("2027-02-17起施行", self.body)
        self.assertIn("第10條", self.body)
        self.assertIn("2026-11-19通過民法繼承編配套修正草案", self.body)
        self.assertIn("不是現行法律", self.body)
        self.assertIn("草案施行時程為", self.body)
        self.assertIn("第1144、1149條自2027-02-17施行", self.body)
        self.assertIn("第1165、1173-1、1173-2條自2028-02-17施行", self.body)
        normalized, _ = normalize_reader_item_v5(self.item)
        self.assertEqual(normalized, self.item)
        self.assertIn("2026-11-20", self.record["legal_temporal_checks"][2]["cutoff_at"])
        self.assertIn("沒有可配對母體", self.record["statistics_assessed"][0]["population"])
        self.assertIn("不能換算個人爭議機率", self.record["frequency_assessment"])
        self.assertEqual(self.record["professional_review"]["status"], "pending")

    def test_batch_evidence_hashes_and_live_coverage_are_consistent(self):
        self.assertEqual(git_history.rewritten_revision(self.bundle["baseline_main_sha"]), BASE)
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(self.record["source_bundle_sha256"], sha256((ROOT / BUNDLE_PATH).read_bytes()))
        self.assertRegex(self.record["review_sha256"], r"^[0-9a-f]{64}$")
        progress = self.batch["progress_before_after"]
        before = progress["before"]
        expected = progress["after_expected"]
        delta = progress["delta"]
        self.assertEqual(expected["core_verified"], before["core_verified"] + delta["new_core_entries"])
        self.assertEqual(expected["runtime_sources"], before["runtime_sources"] + delta["runtime_sources"])
        self.assertEqual(expected["source_registry"], before["source_registry"] + delta["source_registry"])
        self.assertEqual(expected["json_files_checked"], before["json_files_checked"] + delta["json_files_checked"])
        self.assertEqual(expected["substantive_rechecks"], before["substantive_rechecks"] + delta["substantive_recheck_events"])
        self.assertGreaterEqual(self.coverage["core_reviewed_entries"], expected["core_verified"])
        self.assertGreaterEqual(self.coverage["publication_completed_entries"], expected["core_verified"])
        self.assertGreaterEqual(self.coverage["registry_sources"], expected["source_registry"])
        self.assertGreaterEqual(self.coverage["json_files_checked"], expected["json_files_checked"])
        self.assertGreaterEqual(len(self.runtime["items"]), expected["runtime_items"])
        self.assertGreaterEqual(len(self.runtime["sources"]), expected["runtime_sources"])
        self.assertGreaterEqual(len(self.register["substantive_rechecks"]), expected["substantive_rechecks"])
        self.assertFalse(self.batch["publication_ready"])


if __name__ == "__main__":
    unittest.main()
