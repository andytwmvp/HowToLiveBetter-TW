"""TW-01-022 NIDSS 2026 surveillance snapshot refresh contract."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import retroactive_audit
from ci_language_policy import audit_drafts
from review_contract import ROOT, validate_runtime


BASE = "7d0e709126129ab5cf277618c46850f65f6026ce"
DATE = "2026-12-15"
DUE = "2027-01-15"
ITEM_ID = "TW-01-022"
SOURCE_ID = "ch01_cdc_ipd_nidss_20261215"
OLD_SOURCE_ID = "ch01_cdc_ipd_nidss_20261027"
BATCH_PATH = "localization/ch01-ipd-surveillance-refresh-20261215.json"
SOURCE_BUNDLE_PATH = "localization/tw-edition/sources/ch01-ipd-surveillance-refresh-20261215.json"


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_bytes(spec):
    return subprocess.check_output(["git", "show", spec], cwd=ROOT)


class Ch01IpdSurveillanceRefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.item = next(row for row in cls.runtime["items"] if row["id"] == ITEM_ID)
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.manifest = next(
            row for row in read_json("localization/manifest.json")["entries"]
            if row["id"] == ITEM_ID
        )
        cls.review = read_json(f"localization/reviews/{ITEM_ID}.json")
        cls.register = read_json("localization/retroactive-review-register-20261019.json")
        cls.prior_register = json.loads(git_bytes(
            f"{BASE}:localization/retroactive-review-register-20261019.json"
        ))
        cls.record = next(
            row for row in cls.register["substantive_rechecks"]
            if row["id"] == ITEM_ID and row["reviewed_at"] == DATE
        )
        cls.batch = read_json(BATCH_PATH)

    def test_article_review_runtime_manifest_and_history_are_synchronized(self):
        raw = (ROOT / self.manifest["target_path"]).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        self.assertEqual(raw.decode("utf-8"), self.item["body"])
        self.assertEqual(digest, self.review["target_sha256"])
        self.assertEqual(digest, self.review["source_reviewed_sha256"])
        self.assertEqual(digest, self.record["after_sha256"])
        self.assertEqual(self.record["before_sha256"], hashlib.sha256(git_bytes(
            f"{BASE}:{self.manifest['target_path']}"
        )).hexdigest())
        self.assertEqual(self.record["prior_review_sha256"], hashlib.sha256(git_bytes(
            f"{BASE}:localization/reviews/{ITEM_ID}.json"
        )).hexdigest())
        self.assertEqual(self.manifest["sources"], self.item["source_ids"])
        self.assertEqual(self.review["source_ids"], self.item["source_ids"])
        self.assertEqual(self.record["source_ids"], self.item["source_ids"])
        self.assertEqual(self.manifest["verified_at"], DATE)
        self.assertEqual(self.review["reviewed_at"], DATE)
        self.assertEqual(self.item["reviewed_at"], DATE)
        self.assertEqual(self.review["review_due_at"], DUE)
        self.assertEqual(self.item["review_due_at"], DUE)
        self.assertEqual(self.record["review_due_at"], DUE)
        self.assertEqual(self.review["source_checks"], self.record["source_checks"])
        self.assertEqual(self.review["limits"], self.record["limits"])
        self.assertEqual(
            {check["url"] for check in self.review["source_checks"]},
            {self.sources[source_id]["url"] for source_id in self.item["source_ids"]},
        )
        self.assertEqual(self.record["status"], "ai_source_rechecked_professional_pending")
        self.assertTrue(self.record["professional_review"]["required"])
        self.assertFalse(self.record["professional_review"]["obtained"])
        self.assertEqual(self.record["prior_revision"], BASE)
        self.assertEqual(self.register["substantive_rechecks"][:len(
            self.prior_register["substantive_rechecks"]
        )], self.prior_register["substantive_rechecks"])
        retroactive_audit.validate_recheck_history(ROOT, self.record, self.item)

    def test_reader_limits_exclude_internal_review_status(self):
        for phrase in ("AI輔助", "專業獨立審閱"):
            self.assertNotIn(phrase, self.item["limits"])
        self.assertIn("不是個人發生率", self.item["limits"])
        self.assertTrue(any("AI輔助" in limit for limit in self.review["limits"]))

    def test_latest_nidss_counts_are_scoped_and_not_converted_to_personal_risk(self):
        body = self.item["body"]
        for claim in ("2026年12月15日07:16更新", "260例", "死亡36人", "12月10日", "非發生率"):
            self.assertIn(claim, body)
        for stale_claim in ("220例", "死亡27例", "截至2026-10-27更新"):
            self.assertNotIn(stale_claim, body)

        stats = {row["indicator"]: row for row in self.record["statistics_assessed"]}
        cases = stats["2026年全國IPD依發病日累計確定病例"]
        deaths = stats["2026年IPD頁面列示的年度累計死亡數"]
        self.assertEqual((cases["numerator"], cases["unit"], cases["denominator"]), (260, "例", None))
        self.assertEqual((deaths["numerator"], deaths["unit"], deaths["denominator"]), (36, "人", None))
        self.assertEqual(cases["scope"], "臺灣全國；本土及境外移入")
        self.assertIn("發病日", cases["event_definition"])
        self.assertIn("系統自動產生", cases["data_type"])
        self.assertIn("可能因系統更新或補正變動", cases["limitations"])
        self.assertIn("不是個人發生率", " ".join(self.record["limits"]))
        self.assertIn("不由死亡數/病例數推算", deaths["limitations"])

    def test_source_history_and_dynamic_coverage_are_preserved(self):
        base_runtime = json.loads(git_bytes(f"{BASE}:localization/tw-edition/runtime.json"))
        base_sources = base_runtime["sources"]
        current_ids = [row["id"] for row in self.runtime["sources"]]
        self.assertEqual(self.runtime["sources"][:len(base_sources)], base_sources)
        self.assertEqual(current_ids[len(base_sources)], SOURCE_ID)
        self.assertIn(OLD_SOURCE_ID, self.sources)
        self.assertEqual(self.record["previous_source_ids"][-1], OLD_SOURCE_ID)
        self.assertEqual(self.record["new_source_ids"], [SOURCE_ID])
        self.assertEqual(self.record["retired_sources"][0]["id"], OLD_SOURCE_ID)
        self.assertTrue(self.batch["sources_retired"][0]["preserved_in_runtime"])

        source_bundle = read_json(SOURCE_BUNDLE_PATH)
        self.assertEqual(len(source_bundle["sources"]), 1)
        row = source_bundle["sources"][0]
        self.assertEqual(row[0], SOURCE_ID)
        self.assertEqual(row[2], self.sources[SOURCE_ID]["url"])

        coverage = read_json("localization/tw-edition/coverage.json")
        live = audit_drafts()
        self.assertEqual(coverage["json_files_checked"], live["json_files_checked"])
        self.assertEqual(coverage["registry_sources"], live["registry_sources"])
        self.assertEqual(self.batch["counts_before"]["core_completed"], 358)
        self.assertEqual(self.batch["counts_after"]["core_completed"], 358)
        self.assertEqual(self.batch["counts_after"]["core_total"], 765)
        self.assertEqual(self.batch["counts_after"]["substantive_rechecks"], 501)
        # Batch counts describe this historical change; later batches can add records.
        base_coverage = json.loads(git_bytes(f"{BASE}:localization/tw-edition/coverage.json"))
        after = self.batch["counts_after"]
        self.assertEqual(after["runtime_sources"], len(base_sources) + 1)
        self.assertEqual(after["source_registry"], base_coverage["registry_sources"] + 1)
        self.assertEqual(after["json_files_checked"], base_coverage["json_files_checked"] + 2)
        self.assertEqual(after["substantive_rechecks"], len(self.prior_register["substantive_rechecks"]) + 1)
        self.assertGreaterEqual(len(self.runtime["sources"]), after["runtime_sources"])
        self.assertGreaterEqual(live["registry_sources"], after["source_registry"])
        self.assertGreaterEqual(live["json_files_checked"], after["json_files_checked"])
        self.assertGreaterEqual(len(self.register["substantive_rechecks"]), after["substantive_rechecks"])
        self.assertFalse(coverage["publication_ready"])
        self.assertFalse(self.batch["counts_after"]["publication_ready"])


if __name__ == "__main__":
    unittest.main()
