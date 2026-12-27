"""第1章HIV、PrEP與賭博危害四篇歷史實質再審契約。"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from reader_copy_test_support import assert_body_version_matches_review_or_cleanup, historical_review_snapshot
from ci_language_policy import audit_drafts
from content_validation import load_json
from retroactive_audit import validate_recheck_history
from review_contract import ROOT, validate_entry, validate_runtime

BASE = "55ad74e676a3f325972ede0f6df8afc617514412"
EVIDENCE = "localization/ch01-gambling-hiv-prep-recheck-20261027.json"
IDS = {"TW-01-030", "TW-01-031", "TW-01-037", "TW-01-038"}
NEW_SOURCE_IDS = {
    "ch01_gambling_mohw_1925_20250828",
    "ch01_prep_selfpay_20261008",
    "ch01_hiv_nidss_20261027",
}


def read(path):
    return load_json(ROOT / path)


def old(path):
    return json.loads(
        subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT, text=True)
    )


class Ch01GamblingHivPrepRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = read(EVIDENCE)
        cls.runtime = validate_runtime()
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = {entry["id"]: entry for entry in read("localization/manifest.json")["entries"]}
        cls.register = read("localization/retroactive-review-register-20261019.json")
        cls.rows = cls.register["substantive_rechecks"]
        cls.base_rows = old("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        cls.evidence_items = {item["id"]: item for item in cls.evidence["items"]}

    def test_counts_are_current_and_content_remains_unapproved(self):
        before, after = self.evidence["counts_before"], self.evidence["counts_after"]
        coverage = read("localization/tw-edition/coverage.json")
        live = audit_drafts()
        self.assertEqual(git_history.rewritten_revision(self.evidence["base_main_sha"]), BASE)
        self.assertEqual(set(self.evidence_items), IDS)
        self.assertEqual(self.evidence["new_core_entries"], [])
        self.assertEqual(after["core_completed"], before["core_completed"])
        self.assertEqual(after["core_total"], 765)
        self.assertEqual(after["shared_reader_items"], before["shared_reader_items"])
        self.assertEqual(after["substantive_rechecks"], before["substantive_rechecks"] + 4)
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + 3)
        self.assertEqual(after["source_registry"], before["source_registry"] + 3)
        self.assertEqual(after["json_files_checked"], before["json_files_checked"] + 2)
        for field in (
            "json_files_checked", "registry_sources", "unique_draft_entries",
            "entries_without_any_draft", "unresolved_source_ids",
            "unresolved_reference_occurrences",
        ):
            self.assertEqual(coverage[field], live[field])
        self.assertEqual(after["topics_with_any_content"], 498)
        self.assertEqual(after["topics_without_content"], 267)
        self.assertFalse(self.evidence["publication_ready"])
        self.assertFalse(after["publication_ready"])
        self.assertFalse(coverage["publication_ready"])

    def test_review_hashes_source_ids_and_append_only_history_are_synchronized(self):
        base_manifest = {entry["id"]: entry for entry in old("localization/manifest.json")["entries"]}
        records = {
            item["id"]: item for item in self.rows
            if item.get("reviewed_at") == "2026-10-27" and item["id"] in IDS
        }
        self.assertEqual(self.rows[:len(self.base_rows)], self.base_rows)
        self.assertGreaterEqual(len(self.rows), len(self.base_rows) + 4)
        self.assertEqual(set(records), IDS)
        for item_id in IDS:
            with self.subTest(item=item_id):
                ev = self.evidence_items[item_id]
                body = (ROOT / ev["target_path"]).read_bytes()
                body_hash = hashlib.sha256(body).hexdigest()
                item = self.items[item_id]
                current_review = read(f"localization/reviews/{item_id}.json")
                entry = self.manifest[item_id]
                record = records[item_id]
                # Validate the immutable historical edge, including the source
                # and review snapshots, before checking the current chain.
                from retroactive_audit import _historical_recheck_edges, assert_preserved_or_rechecked
                edges = [(old_item, reviewed, row)
                         for old_item, reviewed, row in _historical_recheck_edges(ROOT, item_id)
                         if row["after_sha256"] == ev["after_sha256"]]
                self.assertEqual(len(edges), 1)
                _, reviewed, historical_record = edges[0]
                self.assertEqual(historical_record, record)
                self.assertEqual(hashlib.sha256(reviewed["body"].encode()).hexdigest(), ev["after_sha256"])
                self.assertEqual(reviewed["source_ids"], ev["source_ids"])
                self.assertEqual(ev["previous_source_ids"], base_manifest[item_id]["sources"])
                self.assertEqual(reviewed["reviewed_at"], "2026-10-27")
                self.assertEqual(reviewed["review_status"], "source_checked")
                self.assertEqual(hashlib.sha256(body).hexdigest(), current_review["target_sha256"])
                self.assertEqual(body.decode("utf-8"), item["body"])
                self.assertEqual(entry["sources"], item["source_ids"])
                self.assertEqual({check["url"] for check in current_review["source_checks"]},
                                 {self.sources[s]["url"] for s in item["source_ids"]})
                assert_preserved_or_rechecked(self, reviewed, item)
                self.assertEqual(record["status"], "ai_source_rechecked_professional_pending")
                self.assertEqual(git_history.rewritten_revision(record["prior_revision"]), BASE)
                self.assertEqual(record["before_sha256"], ev["before_sha256"])
                # Later reader-copy cleanup has its own hash edge; the substantive
                # recheck's after hash must remain the original reviewed revision.
                self.assertEqual(record["after_sha256"], ev["after_sha256"])
                self.assertEqual(record["prior_review_sha256"], ev["prior_review_sha256"])
                self.assertEqual(record["source_ids"], ev["source_ids"])
                self.assertEqual(record["source_ids"], ev["source_ids"])
                old_body = subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(ev["prior_body_git_ref"])], cwd=ROOT)
                old_review = subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(ev["prior_review_git_ref"])], cwd=ROOT)
                self.assertEqual(hashlib.sha256(old_body).hexdigest(), ev["before_sha256"])
                self.assertEqual(hashlib.sha256(old_review).hexdigest(), ev["prior_review_sha256"])


    def test_sources_are_additive_and_old_source_history_is_preserved(self):
        base_runtime = old("localization/tw-edition/runtime.json")
        base_ids = [source["id"] for source in base_runtime["sources"]]
        current_ids = [source["id"] for source in self.runtime["sources"]]
        self.assertEqual(current_ids[:len(base_ids)], base_ids)
        added = self.runtime["sources"][len(base_ids):]
        batch_added = self.evidence["sources_added"]
        batch_ids = [source["id"] for source in batch_added]
        self.assertEqual(len(batch_ids), len(NEW_SOURCE_IDS))
        self.assertEqual(set(batch_ids), NEW_SOURCE_IDS)
        self.assertEqual([source["id"] for source in added[:len(batch_ids)]], batch_ids)
        self.assertTrue(set(batch_ids).issubset({source["id"] for source in added}))
        for prior in base_runtime["sources"]:
            self.assertEqual(self.sources[prior["id"]], prior)
        catalog = read("localization/tw-edition/sources/ch01-gambling-hiv-prep-recheck-20261027.json")
        self.assertEqual([row[0] for row in catalog["sources"]], batch_ids)
        for row, source in zip(catalog["sources"], batch_added):
            self.assertEqual(row[2], source["url"])
            self.assertEqual(row[3], source["supports"])
        old_monthly = next(source for source in base_runtime["sources"] if source["id"] == "ch01_hiv_monthly_202609")
        self.assertEqual(self.sources[old_monthly["id"]], old_monthly)
        retired = next(source for source in self.evidence["sources_retired"] if source["id"] == "ch01_gambling_mental")
        former = next(source for source in base_runtime["sources"] if source["id"] == retired["id"])
        self.assertEqual(self.sources[former["id"]], former)
        self.assertEqual(
            hashlib.sha256(json.dumps(former, ensure_ascii=False, sort_keys=True).encode()).hexdigest(),
            retired["prior_source_sha256"],
        )
        self.assertTrue(retired["preserved_in_runtime"])

    def test_statistics_and_reader_guidance_keep_their_scope(self):
        stats = {item["id"]: item for item in self.evidence["statistics"]}
        current = stats["hiv_diagnosis_cases_2026_asof_20261027"]
        prior_year = stats["hiv_diagnosis_cases_2025_full_year_asof_20261027"]
        self.assertEqual((current["value"], current["numerator"], current["denominator"]), (837, 837, None))
        self.assertEqual((prior_year["value"], prior_year["numerator"], prior_year["denominator"]), (1027, 1027, None))
        for stat in (current, prior_year):
            self.assertIn("診斷日", stat["event_definition"])
            self.assertIn("本國籍及非本國籍", stat["geography"])
            self.assertIn("資料更新時間2026-10-27 07:16", stat["method"])
            self.assertTrue(stat["limitations"])
        bodies = {key: self.items[key]["body"] for key in IDS}
        prior_hiv = next(r for r in self.rows if r["id"] == "TW-01-031"
                         and r["reviewed_at"] == "2026-10-27")
        hiv_snapshot = historical_review_snapshot(self, "TW-01-031", "2026-10-27", prior_hiv)
        bodies["TW-01-031"] = hiv_snapshot["item"]["body"]
        self.assertIn("72小時內", bodies["TW-01-030"])
        self.assertIn("24小時內最佳", bodies["TW-01-030"])
        self.assertIn("2019-08-13", bodies["TW-01-030"])
        self.assertIn("資料更新2026-10-27", bodies["TW-01-030"])
        self.assertIn("3至12週", bodies["TW-01-031"])
        self.assertIn("當次（3日內）", bodies["TW-01-031"])
        self.assertIn("只補助該次就醫", bodies["TW-01-031"])
        self.assertIn("不能取代119、急診或賭博成癮治療", bodies["TW-01-037"])
        self.assertIn("目前沒有具全國代表性", bodies["TW-01-037"])
        self.assertIn("412-8518轉2", bodies["TW-01-037"])
        self.assertIn("自費院所名冊2026-11-26", bodies["TW-01-038"])
        self.assertIn("35歲（含）以下", bodies["TW-01-038"])
        self.assertNotIn("約七成", bodies["TW-01-038"])
        for key in IDS:
            review = (hiv_snapshot["review"] if key == "TW-01-031"
                      else read(f"localization/reviews/{key}.json"))
            if "professional_review" in review:
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertTrue(review["professional_review"]["required"])
            self.assertTrue(any("專業獨立審閱" in limit or "專業人員獨立審閱" in limit
                                for limit in review["limits"]))


if __name__ == "__main__":
    unittest.main()
