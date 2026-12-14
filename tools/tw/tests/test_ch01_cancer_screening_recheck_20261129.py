"""第1章癌症篩檢制度與統計歷史再審契約。"""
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
    _pre_cleanup_reviewed_item,
    _reader_fields_sha256,
    validate_recheck_history,
)

BASE = "88e23b29c840525cb24a3b879f02c4dfe2f98ccf"
DATE = "2026-11-29"
DUE = "2027-02-28"
IDS = ["TW-01-017", "TW-01-018", "TW-01-019", "TW-01-024"]
BATCH_PATH = "localization/ch01-cancer-screening-recheck-20261129.json"
BUNDLE_PATH = "localization/tw-edition/sources/ch01-cancer-screening-recheck-20261129.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
RUNTIME_PATH = "localization/tw-edition/runtime.json"
MANIFEST_PATH = "localization/manifest.json"
NEW_SOURCE_IDS = [
    "hpa_cancer_registry_latest_20261129",
    "hpa_cervical_screening_service_20260911",
    "hpa_preventive_service_faq_20261125",
]


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def digest_json(value):
    return digest(json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8"))


class CancerScreeningRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = {item["id"]: item for item in read_json(MANIFEST_PATH)["entries"]}
        cls.coverage = read_json("localization/tw-edition/coverage.json")
        cls.register = read_json(REGISTER_PATH)
        cls.batch = read_json(BATCH_PATH)
        cls.bundle = read_json(BUNDLE_PATH)
        cls.rows = {row["id"]: row for row in cls.batch["items"]}

    def test_rechecks_preserve_prior_histories_and_bind_current_hashes(self):
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(self.batch["scope"], IDS)
        self.assertEqual((self.batch["reviewed_at"], self.batch["review_due_at"]), (DATE, DUE))
        baseline_register = json.loads(git_bytes(BASE, REGISTER_PATH))
        self.assertEqual(
            self.register["substantive_rechecks"][:len(baseline_register["substantive_rechecks"])],
            baseline_register["substantive_rechecks"],
        )
        baseline_runtime = json.loads(git_bytes(BASE, RUNTIME_PATH))
        old_items = {item["id"]: item for item in baseline_runtime["items"]}
        for item_id in IDS:
            row = self.rows[item_id]
            history_row = next(x for x in reversed(self.register["substantive_rechecks"]) if x["id"] == item_id)
            item = self.items[item_id]
            review_path = f"localization/reviews/{item_id}.json"
            review = read_json(review_path)
            baseline_review_bytes = git_bytes(BASE, review_path)
            body_bytes = (ROOT / item["target_path"]).read_bytes()
            self.assertEqual(
                git_history.rewritten_git_object_spec(row["prior_body_git_ref"]),
                f"{BASE}:{item['target_path']}",
            )
            self.assertEqual(git_history.rewritten_revision(history_row["prior_revision"]), BASE)
            self.assertEqual(history_row["before_sha256"], digest(git_bytes(BASE, item["target_path"])))
            self.assertEqual(history_row["previous_body"], old_items[item_id]["body"])
            self.assertEqual(history_row["prior_review_sha256"], digest(baseline_review_bytes))
            self.assertEqual(history_row["after_sha256"], digest(history_row["body"].encode("utf-8")))
            body_sha = digest(body_bytes)
            cleanup = None
            if item["body"] == history_row["body"]:
                self.assertEqual(item["body"], history_row["body"])
            else:
                cleanup = next((copy_row for copy_row in reversed(self.register["reader_copy_cleanups"])
                                if copy_row.get("id") == item_id
                                and copy_row.get("after_sha256") == body_sha
                                and copy_row.get("after_reader_sha256") == _reader_fields_sha256(item)), None)
                self.assertIsNotNone(cleanup, f"{item_id} must have an active reader-copy cleanup")
                reviewed_item = _pre_cleanup_reviewed_item(
                    ROOT,
                    item,
                    cleanup,
                    target_sha256=history_row["after_sha256"],
                )
                self.assertEqual(reviewed_item["body"], history_row["body"])
            self.assertEqual(review["target_sha256"], digest(body_bytes))
            expected_reviewed_sha = cleanup["before_sha256"] if cleanup else history_row["after_sha256"]
            self.assertEqual(review["source_reviewed_sha256"], expected_reviewed_sha)
            self.assertEqual(review["source_checks"], history_row["source_checks"])
            self.assertEqual(review["prior_review_sha256"], digest(baseline_review_bytes))
            self.assertEqual((review["reviewed_at"], review["review_due_at"]), (DATE, DUE))
            self.assertEqual((item["reviewed_at"], item["review_due_at"]), (DATE, DUE))
            self.assertEqual(self.manifest[item_id]["verified_at"], DATE)
            self.assertEqual(self.manifest[item_id]["sources"], item["source_ids"])
            self.assertEqual(item["source_ids"], row["source_ids"])
            self.assertIn(history_row, self.register["substantive_rechecks"])
            validate_recheck_history(ROOT, history_row, item)

    def test_sources_are_current_and_citations_match_each_item(self):
        self.assertEqual(self.batch["new_source_ids"], NEW_SOURCE_IDS)
        self.assertEqual(git_history.rewritten_revision(self.bundle["baseline_main_sha"]), BASE)
        self.assertEqual(self.bundle["checked_at"], DATE)
        expected_catalog = [
            [source_id, self.sources[source_id]["title"], self.sources[source_id]["url"], self.sources[source_id]["supports"]]
            for source_id in NEW_SOURCE_IDS
        ]
        self.assertEqual(self.bundle["sources"], expected_catalog)
        self.assertEqual(self.bundle["updated_sources"], [])
        self.assertEqual(self.batch["source_bundle_sha256"], digest((ROOT / BUNDLE_PATH).read_bytes()))
        for item_id in IDS:
            item = self.items[item_id]
            review = read_json(f"localization/reviews/{item_id}.json")
            item_urls = {self.sources[source_id]["url"] for source_id in item["source_ids"]}
            body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", item["body"]))
            checked_urls = {check["url"] for check in review["source_checks"]}
            self.assertEqual(body_urls, item_urls)
            self.assertEqual(checked_urls, item_urls)
            self.assertTrue(all(check.get("source_id") in item["source_ids"] for check in review["source_checks"]))
            self.assertEqual(review["source_bundle_sha256"], self.batch["source_bundle_sha256"])
            self.assertEqual(row_id_sources(item_id, self.rows[item_id]), item["source_ids"])
        faq = self.sources["hpa_preventive_service_faq_20261125"]
        # Keep the 11/29 source snapshot immutable; the corrected dates belong
        # to the source version rechecked and registered on 12/01.
        self.assertEqual(faq["published_at"], "2026-11-29")
        self.assertEqual(faq["last_updated_at"], "2026-11-29")
        self.assertEqual(faq["effective_at"], "2027-01-01")
        self.assertIn("35至36、45至46、65至66", faq["supports"])
        current_faq = self.sources["hpa_preventive_service_faq_20261201"]
        self.assertEqual(current_faq["published_at"], "2026-11-25")
        self.assertEqual(current_faq["last_updated_at"], "2026-11-25")

    def test_2027_cervical_rules_are_separated_from_2026_service_and_clinical_advice(self):
        item = self.items["TW-01-018"]
        body = item["body"]
        self.assertIn("2026年仍依現行服務表列35、45、65歲當年度一次HPV", body)
        self.assertIn("2027年HPV給付年齡依「就醫年減出生年」核對，範圍列35至36、45至46、65至66", body)
        self.assertIn("不代表個人臨床上適合或需要檢查", body)
        self.assertIn("若改由其他院所續辦，帶上次結果", body)
        self.assertIn("按預約院所指示。", body)
        self.assertNotIn("按預約院所指示，\n", body)
        self.assertEqual(item["limits"], read_json("localization/reviews/TW-01-018.json")["limits"][0])
        self.assertFalse(self.batch["professional_review"]["obtained"])
        self.assertTrue(self.batch["professional_review"]["required"])

    def test_statistics_keep_population_denominators_and_uncertainty_explicit(self):
        expected = {
            "TW-01-017": (91.2, 17779, "女性"),
            "TW-01-018": (7.4, 1429, "女性"),
            "TW-01-019": (43.1, 19074, "人口"),
            "TW-01-024": (44.9, 19986, "人口"),
        }
        for item_id, (value, numerator, unit_marker) in expected.items():
            stats = {record["kind"]: record for record in self.rows[item_id]["statistics_assessed"]}
            incidence = stats["age_standardized_incidence"]
            self.assertEqual((incidence["value"], incidence["numerator"]), (value, numerator))
            self.assertEqual(incidence["period"], "2023")
            self.assertEqual(incidence["scope"], "臺灣全國")
            self.assertIn(unit_marker, incidence["unit"])
            self.assertIsNone(incidence["denominator"])
            self.assertIn("2000年世界標準人口", incidence["data_type"])
            self.assertIn("不是", incidence["limitations"])
        lung_stats = {record["kind"]: record for record in self.rows["TW-01-024"]["statistics_assessed"]}
        service = lung_stats["administrative_screening_service_volume"]
        self.assertEqual((service["value"], service["associated_case_count"]), (277306, 3139))
        self.assertIsNone(service["denominator"])
        self.assertIn("可能含重複", service["population"])
        self.assertIn("不能", service["limitations"])
        for item_id in IDS:
            self.assertIn("個人", self.rows[item_id]["frequency_assessment"])
            self.assertNotIn("AI", self.items[item_id]["body"])
            self.assertNotIn("本批", self.items[item_id]["body"])

    def test_actual_coverage_counts_and_publication_gate_remain_honest(self):
        before = self.batch["counts_before"]
        after = self.batch["counts_after"]
        self.assertEqual(before["json_files_checked"], json.loads(git_bytes(BASE, "localization/tw-edition/coverage.json"))["json_files_checked"])
        self.assertEqual(after["json_files_checked"], before["json_files_checked"] + 2)
        self.assertEqual(after["source_registry"], before["source_registry"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["substantive_rechecks"], before["substantive_rechecks"] + len(IDS))
        self.assertEqual(after["core_reviewed_entries"], before["core_reviewed_entries"])
        # Later evidence batches add JSON files; this stage snapshot must not freeze the live total.
        self.assertGreaterEqual(self.coverage["json_files_checked"], after["json_files_checked"])
        self.assertGreaterEqual(self.coverage["registry_sources"], after["source_registry"])
        manifest = read_json(MANIFEST_PATH)["entries"]
        current_core = sum(
            1 for entry in manifest
            if entry["status"] == "verified"
            and entry["id"].startswith("TW-")
            and not entry["id"].startswith("TW-NAV-")
        )
        self.assertEqual(self.coverage["core_reviewed_entries"], current_core)
        self.assertEqual(self.coverage["publication_total_entries"], 765)
        self.assertFalse(self.coverage["publication_ready"])
        self.assertEqual(audit_drafts(), self.coverage)


def row_id_sources(item_id, row):
    return row["source_ids"]


if __name__ == "__main__":
    unittest.main()
