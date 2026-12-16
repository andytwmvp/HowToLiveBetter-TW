"""第34章孕期用藥、幼兒腹瀉與抗組織胺駕駛安全首次發布契約。"""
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
from source_bundle_test_support import source_bundle_ids_added_since
import retroactive_audit as audit


BASE = "19e67964d8ef9449be857b1d24f9e44b1445c8e1"
DATE = "2026-12-02"
DUE = "2027-03-02"
REGISTER = "localization/retroactive-review-register-20261019.json"
BUNDLE = "localization/tw-edition/sources/ch34-medication-safety-20261202.json"
STAGE = "localization/ch34-medication-safety-20261202.json"
ARTICLES = {
    "TW-34-005": {
        "title": "懷孕期間使用布洛芬等止痛藥，先確認孕週並詢問醫師",
        "path": "locales/zh-TW/book/ch34/TW-34-005.md",
        "source_ids": [
            "tw34_tfda_nsaid_pregnancy_20260602",
            "tw34_tfda_nsaid_pregnancy_label_20260602",
            "tw34_hpa_preeclampsia_aspirin_20260803",
        ],
    },
    "TW-34-008": {
        "title": "幼兒腹瀉先補充水分並留意脫水，不自行餵止瀉藥",
        "path": "locales/zh-TW/book/ch34/TW-34-008.md",
        "source_ids": [
            "tw34_hpa_child_diarrhea_20250828",
            "tw34_tfda_loperamide_children_20261106",
        ],
    },
    "TW-34-012": {
        "title": "服用可能使人嗜睡的抗過敏藥時，先確認能否安全駕駛或操作設備",
        "path": "locales/zh-TW/book/ch34/TW-34-012.md",
        "source_ids": [
            "tw34_tfda_antihistamine_faq_20261021",
            "tw34_tfda_antihistamine_driving_20250704",
            "tw34_traffic_safety_rules_20261106",
            "tw34_weiler_driving_2000",
            "tw34_traffic_safety_rules_history_20261106",
        ],
    },
}
NEW_SOURCE_IDS = {sid for row in ARTICLES.values() for sid in row["source_ids"]}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_json(revision, path):
    raw = subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)
    return json.loads(raw)


def git_bytes(revision, path):
    result = subprocess.run(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT, capture_output=True)
    return result.stdout if result.returncode == 0 else None


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Chapter34MedicationSafetyPublication20261202Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.manifest = {row["id"]: row for row in read("localization/manifest.json")["entries"]}
        cls.live_items = cls.items.copy()
        cls.live_bodies = {key: (ROOT / spec["path"]).read_bytes() for key, spec in ARTICLES.items()}
        # First-publication evidence is immutable even when a later substantive
        # review replaces the live article. Verify the prior snapshot and its
        # registered path to the current version.
        later = read("localization/ch34-medication-safety-recheck-20261216.json")
        revision = later["baseline_main_sha"]
        prior = git_json(revision, "localization/tw-edition/runtime.json")
        prior_items = {row["id"]: row for row in prior["items"]}
        cls.items = {**cls.items, **{key: prior_items[key] for key in ARTICLES}}
        cls.manifest = {row["id"]: row for row in git_json(revision, "localization/manifest.json")["entries"]}
        cls.reviews = {key: git_json(revision, f"localization/reviews/{key}.json") for key in ARTICLES}
        cls.bodies = {key: git_bytes(revision, spec["path"]) for key, spec in ARTICLES.items()}
        cls.bundle = read(BUNDLE)
        cls.stage = read(STAGE)
        cls.coverage = read("localization/tw-edition/coverage.json")
        cls.register = read(REGISTER)

    def test_new_articles_retain_fixed_ids_and_are_first_publications(self):
        baseline_manifest = {row["id"]: row for row in git_json(BASE, "localization/manifest.json")["entries"]}
        baseline_runtime = git_json(BASE, "localization/tw-edition/runtime.json")
        baseline_runtime_ids = [row["id"] for row in baseline_runtime["items"]]
        baseline_register = git_json(BASE, REGISTER)
        current_ids = [row["id"] for row in self.runtime["items"]]
        self.assertEqual([key for key in current_ids if key in set(baseline_runtime_ids)], baseline_runtime_ids)
        self.assertEqual(git_history.rewritten_revision(self.stage["baseline_main_sha"]), BASE)
        self.assertEqual(self.stage["article_ids"], list(ARTICLES))
        for key, spec in ARTICLES.items():
            with self.subTest(id=key):
                previous = baseline_manifest[key]
                self.assertEqual((previous["status"], previous["treatment"], previous["target_path"], previous["sources"]),
                                 ("pending", "unclassified", None, []))
                self.assertEqual(self.manifest[key]["upstream_commit"], previous["upstream_commit"])
                self.assertEqual(self.manifest[key]["upstream_text_sha256"], previous["upstream_text_sha256"])
                self.assertEqual((self.manifest[key]["status"], self.manifest[key]["treatment"], self.manifest[key]["verified_at"]),
                                 ("verified", "taiwan_independent_rewrite", DATE))
                self.assertEqual(self.manifest[key]["target_path"], spec["path"])
                self.assertEqual(self.manifest[key]["sources"], spec["source_ids"])
                self.assertIsNone(git_bytes(BASE, spec["path"]))
                self.assertIsNone(git_bytes(BASE, f"localization/reviews/{key}.json"))
        self.assertEqual(self.register["unpublished_core_inventory"], baseline_register["unpublished_core_inventory"])
        baseline_rechecks = baseline_register["substantive_rechecks"]
        self.assertEqual(self.register["substantive_rechecks"][:len(baseline_rechecks)], baseline_rechecks)
        self.assertGreaterEqual(len(self.register["substantive_rechecks"]), len(baseline_rechecks))
        self.assertEqual(self.stage["counts_before"]["review_rechecks"], len(baseline_register["substantive_rechecks"]))
        self.assertEqual(self.stage["counts_after"]["review_rechecks"], len(baseline_register["substantive_rechecks"]))

    def test_body_runtime_review_source_bundle_and_hashes_are_bound(self):
        chapter = (ROOT / "locales/zh-TW/book/ch34/README.md").read_text(encoding="utf-8")
        listed = [int(n) for n in re.findall(r"TW-34-(\d{3})\.md", chapter)]
        self.assertEqual(len(listed), len(set(listed)), "章節目錄不可重複列出同一篇文章")
        self.assertEqual(listed, sorted(listed), "章節目錄須依固定條目 ID 排序")
        earlier_batch_ids = [1, 2, 3, 4, 5, 8, 12]
        self.assertEqual([number for number in listed if number in earlier_batch_ids], earlier_batch_ids)
        self.assertEqual(self.bundle["checked_at"], DATE)
        self.assertEqual({row[0] for row in self.bundle["sources"]}, NEW_SOURCE_IDS)
        bundle_hash = digest((ROOT / BUNDLE).read_bytes())
        for key, spec in ARTICLES.items():
            with self.subTest(id=key):
                raw = self.bodies[key]
                body = raw.decode("utf-8")
                item = self.items[key]
                review = self.reviews[key]
                batch = next(row for row in self.stage["items"] if row["id"] == key)
                audit.assert_preserved_or_rechecked(self, item, self.live_items[key])
                self.assertEqual(self.live_bodies[key].decode("utf-8"), self.live_items[key]["body"])
                self.assertIn(f"<!-- TW-ID: {key} -->", body)
                self.assertEqual(re.search(r"^# (.+)$", body, re.MULTILINE).group(1), spec["title"])
                self.assertEqual(item["title"], spec["title"])
                self.assertEqual(item["body"], body)
                self.assertEqual(item["target_path"], spec["path"])
                self.assertEqual(item["source_ids"], spec["source_ids"])
                self.assertEqual((item["review_status"], item["reviewed_at"], item["review_due_at"]), ("source_checked", DATE, DUE))
                self.assertEqual(review["target_sha256"], digest(raw))
                self.assertEqual(review["source_reviewed_sha256"], batch["after_sha256"])
                self.assertEqual(review["after_sha256"], batch["after_sha256"])
                self.assertIsNone(review["before_sha256"])
                self.assertIsNone(batch["before_sha256"])
                cleanup = audit._reader_copy_cleanup_for(
                    ROOT, key, digest(raw), audit._reader_fields_sha256(item)
                )
                if cleanup:
                    revision = read("localization/ch34-medication-safety-recheck-20261216.json")["baseline_main_sha"]
                    previous = audit.validate_reader_copy_cleanup_history(ROOT, cleanup, item, snapshot_revision=revision)
                    self.assertEqual(cleanup["before_sha256"], batch["after_sha256"])
                    self.assertEqual(cleanup["after_sha256"], digest(raw))
                    self.assertEqual(review["reader_copy_cleanup"]["after_sha256"], digest(raw))
                    self.assertEqual(digest(previous["body"].encode("utf-8")), batch["after_sha256"])
                else:
                    self.assertEqual((batch["after_sha256"], batch["target_sha256"]), (digest(raw), digest(raw)))
                self.assertEqual(review["source_bundle_path"], BUNDLE)
                self.assertEqual(review["source_bundle_sha256"], bundle_hash)
                self.assertEqual(review["source_ids"], spec["source_ids"])
                self.assertEqual(batch["source_bundle_sha256"], bundle_hash)
                self.assertEqual({row["source_id"] for row in review["source_checks"]}, set(spec["source_ids"]))
                self.assertEqual({row["url"] for row in review["source_checks"]},
                                 {self.sources[sid]["url"] for sid in spec["source_ids"]})
                self.assertEqual(set(re.findall(r"\]\((https://[^)]+)\)", body)),
                                 {self.sources[sid]["url"] for sid in spec["source_ids"]})
                self.assertTrue(review["professional_review"]["required"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(review["professional_review"]["status"], "pending")
                self.assertTrue(review["unresolved_questions"])
                self.assertNotRegex(body, r"(批次摘要|AI協助|本次.{0,12}(?:審查|再審|核對)|CI\s*(?:成功|通過)|PR\s*#\d+|待專業審閱|fork管理)")

    def test_taiwan_topic_accuracy_and_frequency_limits(self):
        pregnancy = (ROOT / ARTICLES["TW-34-005"]["path"]).read_text(encoding="utf-8")
        self.assertIn("滿20週", pregnancy)
        self.assertIn("滿30週起請勿使用", pregnancy)
        self.assertIn("低劑量阿斯匹靈", pregnancy)
        self.assertIn("不要自行開始、加量或停藥", pregnancy)
        self.assertIn("不推估臺灣個人發生機率", pregnancy)
        diarrhea = (ROOT / ARTICLES["TW-34-008"]["path"]).read_text(encoding="utf-8")
        self.assertIn("口服電解質液", diarrhea)
        self.assertIn("兒童使用洛哌丁胺應先由醫師評估", diarrhea)
        self.assertNotIn("五歲以下一律禁用", diarrhea)
        self.assertIn("嬰兒腹瀉超過24小時", diarrhea)
        antihistamine = (ROOT / ARTICLES["TW-34-012"]["path"]).read_text(encoding="utf-8")
        self.assertIn("40名", antihistamine)
        self.assertIn("並未將所有抗組織胺一律列為禁藥", antihistamine)
        self.assertIn("不能用來估算臺灣道路事故機率", antihistamine)
        revision = read("localization/ch34-medication-safety-recheck-20261216.json")["baseline_main_sha"]
        historical_reviews = {key: git_json(revision, f"localization/reviews/{key}.json") for key in ARTICLES}
        legal_dates = historical_reviews["TW-34-012"]["legal_date_assessment"]
        self.assertIsNone(legal_dates["promulgated_at"])
        self.assertIsNone(legal_dates["effective_at"])
        self.assertEqual(legal_dates["latest_amendment"]["amended_provisions"], ["第52-1條", "第61-1條"])
        self.assertIn("未列第114條", legal_dates["assessment"])
        self.assertEqual(len(historical_reviews["TW-34-005"]["statistics_assessed"]), 0)
        self.assertEqual(len(historical_reviews["TW-34-008"]["statistics_assessed"]), 0)
        stats = historical_reviews["TW-34-012"]["statistics_assessed"]
        self.assertEqual(stats[0]["denominator"], {"value": 40, "unit": "名參與者"})
        self.assertIn("非道路事故", stats[0]["event_definition"])
        self.assertIn("不能推估", stats[0]["limitations"])

    def test_sources_coverage_and_publication_state_match_live_data(self):
        baseline_source_ids = {row["id"] for row in git_json(BASE, "localization/tw-edition/runtime.json")["sources"]}
        current_source_ids = set(self.sources)
        self.assertEqual(self.stage["new_source_ids"], [row[0] for row in self.bundle["sources"]])
        self.assertTrue(NEW_SOURCE_IDS.issubset(current_source_ids - baseline_source_ids))
        self.assertTrue(NEW_SOURCE_IDS.issubset(source_bundle_ids_added_since(ROOT, BASE)))
        bundled = {row[0]: row for row in self.bundle["sources"]}
        for sid in NEW_SOURCE_IDS:
            source = self.sources[sid]
            self.assertEqual(bundled[sid], [source["id"], source["title"], source["url"], source["supports"]])
        self.assertEqual(self.coverage, audit_drafts())
        self.assertFalse(self.coverage["publication_ready"])
        self.assertEqual(self.coverage["publication_completed_entries"], publication_report()["publication_completed_entries"])
        before, after = self.stage["counts_before"], self.stage["counts_after"]
        self.assertEqual(after["manifest_entries"], before["manifest_entries"])
        self.assertEqual(after["verified_core_entries"], before["verified_core_entries"] + 3)
        self.assertEqual(after["runtime_items"], before["runtime_items"] + 3)
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["source_registry"], before["source_registry"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["coverage_json_files"], before["coverage_json_files"] + 5)
        self.assertEqual(after["review_rechecks"], before["review_rechecks"])
        self.assertFalse(after["publication_ready"])


if __name__ == "__main__":
    unittest.main()
