"""Validate the November 30 Taiwan poisoning frequency review and its audit edges."""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from retroactive_audit import validate_recheck_history
import retroactive_audit as audit
from review_contract import ROOT, publication_report, validate_runtime


BASE = "888271583291ebfc76c2f712537be13d7e7122d9"
ARTICLE_PATH = "locales/zh-TW/book/ch13/TW-13-020.md"
REVIEW_PATH = "localization/reviews/TW-13-020.json"
BATCH_PATH = "localization/ch13-poison-frequency-recheck-20261130.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
SOURCE_BUNDLE_PATH = "localization/tw-edition/sources/ch13-poison-frequency-recheck-20261130.json"
SOURCE_ID = "ch13_poison_north_taiwan_ed_cohort_2015_2016_20260731"
PCC_NUANCE_SOURCE_ID = "ch13_pcc_poison_caustic_ingestion_20261130"


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def assert_current_v6_cleanup(testcase, register, review, item, body_sha):
    metadata = review.get("reader_copy_cleanup", {})
    testcase.assertEqual(metadata.get("transform"), "reader_copy_cleanup_v6")
    matches = [row for row in register["reader_copy_cleanups"]
               if row.get("id") == item["id"]
               and row.get("transform") == metadata.get("transform")
               and row.get("after_sha256") == body_sha
               and row.get("after_reader_sha256") == metadata.get("after_reader_sha256")]
    testcase.assertEqual(len(matches), 1, item["id"])
    cleanup = matches[0]
    for field in ("transform", "before_sha256", "after_sha256",
                  "before_reader_sha256", "after_reader_sha256"):
        testcase.assertEqual(metadata.get(field), cleanup.get(field), (item["id"], field))
    testcase.assertEqual(review["target_sha256"], body_sha)
    testcase.assertEqual(review["source_reviewed_sha256"], cleanup["before_sha256"])

    prior_register = json.loads(subprocess.check_output(
        ["git", "show", git_history.rewritten_git_object_spec(f"{cleanup['prior_revision']}:{REGISTER_PATH}")], cwd=ROOT, text=True
    ))
    prior_cleanups = prior_register["reader_copy_cleanups"]
    testcase.assertEqual(register["reader_copy_cleanups"][:len(prior_cleanups)], prior_cleanups)
    testcase.assertNotIn(cleanup, prior_cleanups)
    edges = [(old, new, record) for old, new, record in audit._historical_reader_copy_edges(ROOT, item["id"])
             if new == item and record == cleanup]
    testcase.assertEqual(len(edges), 1)
    testcase.assertEqual(digest(edges[0][0]["body"].encode()), cleanup["before_sha256"])
    testcase.assertEqual(digest(edges[0][1]["body"].encode()), cleanup["after_sha256"])


class TaiwanPoisonFrequencyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live_runtime = validate_runtime(ROOT)
        cls.live_item = next(i for i in cls.live_runtime["items"] if i["id"] == "TW-13-020")
        cls.snapshot_revision = "6a43f624001fca4b63ea9c8f6f1aa7a2294124c2"
        def snapshot(path, raw=False):
            data = subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(cls.snapshot_revision + ":" + path)], cwd=ROOT)
            return data if raw else json.loads(data)
        cls.snapshot = staticmethod(snapshot)
        cls.runtime = snapshot("localization/tw-edition/runtime.json")
        cls.runtime_items = {item["id"]: item for item in cls.runtime["items"]}
        cls.runtime_sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = snapshot("localization/manifest.json")
        cls.manifest_item = next(row for row in cls.manifest["entries"] if row["id"] == "TW-13-020")
        cls.review = snapshot(REVIEW_PATH)
        cls.batch = read_json(BATCH_PATH)
        cls.batch_item = cls.batch["items"][0]
        cls.register = snapshot(REGISTER_PATH)
        cls.source_bundle = read_json(SOURCE_BUNDLE_PATH)
        cls.history = cls.register["substantive_rechecks"]
        cls.recheck = next(
            row for row in cls.history
            if row.get("id") == "TW-13-020" and row.get("reviewed_at") == "2026-11-30"
        )
        current_digest = digest(cls.runtime_items["TW-13-020"]["body"].encode("utf-8"))
        cls.copy_cleanup = next(
            row for row in reversed(cls.register["reader_copy_cleanups"])
            if row.get("id") == "TW-13-020"
            and row.get("transform") == "reader_copy_cleanup_v6"
            and row.get("after_sha256") == current_digest
        )
        cls.recheck_copy_cleanup = next(
            row for row in cls.register["reader_copy_cleanups"]
            if row.get("id") == "TW-13-020"
            and row.get("transform") == "reader_copy_cleanup_v5"
            and row.get("before_sha256") == cls.recheck["after_sha256"]
        )
        cls.baseline_runtime = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/runtime.json"], cwd=ROOT, text=True
        ))
        cls.baseline_body = subprocess.check_output(
            ["git", "show", f"{BASE}:{ARTICLE_PATH}"], cwd=ROOT
        )
        cls.baseline_register = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:{REGISTER_PATH}"], cwd=ROOT, text=True
        ))
        cls.coverage = read_json("localization/tw-edition/coverage.json")
        cls.publication = publication_report(ROOT)
        source_ids = set()
        for path in (ROOT / "localization/tw-edition/sources").glob("*.json"):
            source_ids.update(row[0] for row in json.loads(path.read_text(encoding="utf-8"))["sources"])
        cls.source_registry_ids = source_ids
        cls.baseline_coverage = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/coverage.json"], cwd=ROOT, text=True
        ))

    def test_article_hashes_sources_manifest_and_review_match(self):
        article = self.snapshot(ARTICLE_PATH, raw=True)
        body = article.decode("utf-8")
        item = self.runtime_items["TW-13-020"]
        body_sha = digest(article)

        self.assertEqual(body, item["body"])
        self.assertEqual(body_sha, self.review["target_sha256"])
        self.assertEqual(self.batch_item["after_sha256"], self.recheck["after_sha256"])
        self.assertEqual(self.batch_item["source_reviewed_sha256"], self.recheck["after_sha256"])
        self.assertEqual(self.recheck_copy_cleanup["before_sha256"], self.recheck["after_sha256"])
        self.assertEqual(self.recheck_copy_cleanup["after_sha256"], self.copy_cleanup["before_sha256"])
        self.assertEqual(self.copy_cleanup["after_sha256"], body_sha)
        audit.assert_preserved_or_rechecked(self, item, self.live_item)
        assert_current_v6_cleanup(self, self.register, self.review, item, body_sha)
        latest = next(r for r in reversed(read_json(REGISTER_PATH)["substantive_rechecks"]) if r["id"] == "TW-13-020")
        validate_recheck_history(ROOT, latest, self.live_item)
        # The historical cleanup is checked against its committed snapshot.
        self.assertEqual(self.copy_cleanup["after_sha256"], body_sha)
        self.assertEqual(item["source_ids"], self.manifest_item["sources"])
        self.assertEqual(item["source_ids"], self.batch_item["source_ids"])
        self.assertEqual(self.manifest_item["status"], "verified")
        self.assertEqual(item["review_status"], "source_checked")
        self.assertEqual((item["reviewed_at"], item["review_due_at"]), ("2026-11-30", "2027-02-28"))

        body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", body))
        review_urls = {row["url"] for row in self.review["source_checks"]}
        runtime_urls = {self.runtime_sources[source_id]["url"] for source_id in item["source_ids"]}
        self.assertEqual(body_urls, review_urls)
        self.assertEqual(body_urls, runtime_urls)
        self.assertEqual(self.batch_item["review_sha256"], self.recheck_copy_cleanup["prior_review_sha256"])
        self.assertEqual(self.review["source_bundle_path"], SOURCE_BUNDLE_PATH)
        self.assertEqual(self.review["source_bundle_sha256"], digest((ROOT / SOURCE_BUNDLE_PATH).read_bytes()))
        self.assertEqual(self.batch_item["source_bundle_sha256"], self.review["source_bundle_sha256"])

    def test_research_frequency_uses_correct_scope_and_exclusion_terms(self):
        body = self.runtime_items["TW-13-020"]["body"]
        source = self.runtime_sources[SOURCE_ID]
        statistics = {row["topic"]: row for row in self.review["statistics_assessed"]}
        visit_rate = next(row for row in statistics.values() if "全部急診就診" in row["topic"])
        severity = next(row for row in statistics.values() if "PSS第3至4級比例" in row["topic"])

        self.assertIn("每千次急診就診約有4.7次", body)
        self.assertIn("2,470名中毒患者中，285人（11.5%）", body)
        self.assertIn("排除食源性感染及病歷不完整個案", body)
        self.assertIn("將食物相關中毒列在其他毒物類別", body)
        self.assertNotIn("排除食物中毒", body)
        self.assertEqual(source["url"], "https://link.springer.com/article/10.1186/s12873-026-01709-2")
        self.assertEqual((visit_rate["numerator"], visit_rate["value"]), (2470, "每1,000次急診就診約4.7次中毒就醫（0.47%）"))
        self.assertIn("未列全部急診就診總人次", visit_rate["denominator"])
        self.assertEqual((severity["numerator"], severity["denominator"], severity["value"]), (285, 2470, "285／2,470（11.5%）"))
        self.assertIn("2015至2016年", severity["period"])
        self.assertIn("兩家醫學中心", severity["geographic_scope"])
        self.assertIn("急診及住院期間觀察到的最嚴重臨床結果", severity["event_definition"])
        self.assertIn("不能換算全台", self.review["frequency_assessment"])
        self.assertIn("食源性感染", source["supports"])

    def test_emergency_actions_and_poison_center_advice_are_nuanced(self):
        body = self.runtime_items["TW-13-020"]["body"]
        self.assertLess(body.index("立即撥119"), body.index("## 台灣急診資料與限制"))
        self.assertIn("02-2871-7121", body)
        self.assertIn("禁止自行催吐", body)
        self.assertIn("牛奶不是解毒劑", body)
        self.assertIn("腐蝕性或刺激性物質後，少量水或牛奶可能稍微緩解不適", body)
        self.assertIn("昏迷或吞嚥不安全時，不要經口餵食或飲水", body)
        self.assertNotIn("不要自行餵牛奶", body)
        self.assertTrue(self.review["professional_review"]["required"])
        self.assertFalse(self.review["professional_review"]["obtained"])

    def test_append_only_recheck_retains_previous_review_and_sources(self):
        current_rows = [row for row in self.history if row["id"] == "TW-13-020"]
        prior_rows = [row for row in self.baseline_register["substantive_rechecks"] if row["id"] == "TW-13-020"]
        current_recheck = [row for row in current_rows if row.get("reviewed_at") == "2026-11-30"]
        baseline_item = next(row for row in self.baseline_runtime["items"] if row["id"] == "TW-13-020")
        baseline_review_sha = digest(subprocess.check_output(
            ["git", "show", f"{BASE}:{REVIEW_PATH}"], cwd=ROOT
        ))

        self.assertEqual(self.history[:len(self.baseline_register["substantive_rechecks"])], self.baseline_register["substantive_rechecks"])
        self.assertEqual(len(current_rows), len(prior_rows) + 1)
        self.assertEqual(len(current_recheck), 1)
        self.assertEqual(current_recheck[0], self.batch_item)
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(self.batch_item["before_sha256"], digest(self.baseline_body))
        self.assertEqual(self.batch_item["previous_body"], self.baseline_body.decode("utf-8"))
        self.assertEqual(self.batch_item["prior_review_sha256"], baseline_review_sha)
        self.assertEqual(self.batch_item["prior_source_reviewed_sha256"], digest(self.baseline_body))
        self.assertEqual(self.batch_item["source_ids"][:1], self.batch_item["previous_source_ids"])
        self.assertEqual(self.batch_item["new_source_ids"], [SOURCE_ID, PCC_NUANCE_SOURCE_ID])
        self.assertEqual(self.batch_item["professional_review"]["obtained"], False)

    def test_source_bundle_registry_and_coverage_are_synchronized(self):
        rows = self.source_bundle["sources"]
        self.assertEqual({row[0] for row in rows}, {SOURCE_ID, PCC_NUANCE_SOURCE_ID})
        self.assertEqual(set(self.batch["new_source_ids"]), {row[0] for row in rows})
        for source_id, _, url, supports in rows:
            self.assertEqual(self.runtime_sources[source_id]["url"], url)
            self.assertEqual(self.runtime_sources[source_id]["supports"], supports)
        baseline_sources = {row["id"]: row for row in self.baseline_runtime["sources"]}
        self.assertEqual(self.runtime_sources["ch13_pcc_poison_20261103"], baseline_sources["ch13_pcc_poison_20261103"])
        runtime_source_ids = [source["id"] for source in self.runtime["sources"]]
        self.assertEqual(len(runtime_source_ids), len(set(runtime_source_ids)))
        self.assertEqual(
            self.batch["counts_after"]["json_files_checked"],
            self.baseline_coverage["json_files_checked"] + 2,
        )
        self.assertGreaterEqual(
            self.coverage["json_files_checked"],
            self.batch["counts_after"]["json_files_checked"],
        )
        self.assertEqual(self.coverage["registry_sources"], len(self.source_registry_ids))
        self.assertEqual(
            self.batch["counts_after"]["source_registry"],
            self.baseline_coverage["registry_sources"] + len(rows),
        )
        self.assertGreaterEqual(
            self.coverage["registry_sources"],
            self.batch["counts_after"]["source_registry"],
        )
        self.assertEqual(self.coverage["publication_completed_entries"], self.publication["publication_completed_entries"])
        self.assertEqual(self.coverage["publication_total_entries"], self.publication["publication_total_entries"])
        self.assertEqual(self.coverage["publication_ready"], self.publication["publication_ready"])
        self.assertGreaterEqual(self.coverage["publication_completed_entries"], self.baseline_coverage["publication_completed_entries"])
        self.assertEqual(self.batch["counts_after"]["core_reviewed_entries"], self.baseline_coverage["publication_completed_entries"])
        self.assertEqual(self.batch["counts_before"]["json_files_checked"], self.baseline_coverage["json_files_checked"])
        self.assertEqual(self.batch["counts_before"]["source_registry"], self.baseline_coverage["registry_sources"])


if __name__ == "__main__":
    unittest.main()
