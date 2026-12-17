"""第34章四篇用藥安全正文首次發布與來源契約。"""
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

BASE = "9eda715bf8724e6b853fceddd9cdd5d3c1261c44"
DATE = "2026-12-13"
DUE = "2027-03-13"
REGISTER = "localization/retroactive-review-register-20261019.json"
BUNDLE = "localization/tw-edition/sources/ch34-medication-safety-20261213.json"
STAGE = "localization/ch34-medication-safety-20261213.json"
ARTICLES = {
    "TW-34-006": {
        "title": "火燒心想自行用藥？先核對奧美拉唑產品標示",
        "path": "locales/zh-TW/book/ch34/TW-34-006.md",
        "source_ids": [
            "tw34_tfda_omeprazole_otc_060479",
            "tw34_tfda_omeprazole_rx_045016",
            "tw34_tfda_medicine_classification_20250115",
            "tw34_nhi_er_triage_20231225",
            "ch01_nfa_ambulance_use_guide_2018",
            "tw34_twb_gerd_study_2024",
        ],
    },
    "TW-34-007": {
        "title": "普通感冒通常不需要抗生素；看診時可詢問診斷理由",
        "path": "locales/zh-TW/book/ch34/TW-34-007.md",
        "source_ids": [
            "tw34_nhi_antimicrobial_rule_20261123",
            "tw34_nhi_antimicrobial_listing_20261123",
            "tw34_nhi_antibiotic_denial_codes_2026",
            "tw34_tfda_medicine_classification_20250115",
            "tw34_tfda_antimicrobial_resistance_2026",
            "tw34_cdc_influenza_faq_20260731",
            "tw34_nhi_antibiotic_rate_20261108",
            "ch01_nfa_ambulance_use_guide_2018",
        ],
    },
    "TW-34-009": {
        "title": "頭痛常需要止痛藥時，記錄用藥天數並就醫評估",
        "path": "locales/zh-TW/book/ch34/TW-34-009.md",
        "source_ids": [
            "tw34_ichd3_moh_2018",
            "tw34_ichd3_simple_analgesic_2018",
            "tw34_ichd3_multiple_class_moh_2018",
            "tw34_ths_moh_education_2022",
            "tw34_ths_acute_migraine_guideline_2026",
            "tw34_ths_headache_diary_2022",
            "tw34_ths_stroke_warning_2022",
            "tw34_vghtpe_headache_care",
            "ch01_nfa_ambulance_use_guide_2018",
            "tw34_taipei_community_headache_2001",
            "tw34_taiwan_adolescent_headache_2006",
            "tw34_taiwan_moh_review_2008",
        ],
    },
    "TW-34-011": {
        "title": "服用抗生素時，先確認酒精交互作用與產品標示",
        "path": "locales/zh-TW/book/ch34/TW-34-011.md",
        "source_ids": [
            "tw34_tfda_alcohol_interactions_20250128",
            "tw34_tfda_brosym_permit_058156",
            "tw34_tty_brosym_insert_20240521",
            "tw34_orire_metronidazole_alcohol_review_2026",
            "ch01_nfa_ambulance_use_guide_2018",
        ],
    },
}
NEW_SOURCE_IDS = {sid for row in ARTICLES.values() for sid in row["source_ids"]} - {
    "ch01_nfa_ambulance_use_guide_2018"
}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_json(revision, path):
    raw = subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)
    return json.loads(raw)


def git_bytes(revision, path):
    result = subprocess.run(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT, capture_output=True)
    return result.stdout if result.returncode == 0 else None


def git_added_revision(path):
    revisions = subprocess.check_output(
        ["git", "log", "--reverse", "--format=%H", "--diff-filter=A", "--", path],
        cwd=ROOT,
        text=True,
    ).splitlines()
    if len(revisions) != 1:
        raise AssertionError(f"{path} 的首次加入版本應唯一，實際為 {len(revisions)} 筆")
    return revisions[0]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Chapter34MedicationSafetyPublication20261213Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        validate_runtime()
        snapshot = "c43c0752279dd4f176937bae379830cd423c9cee"
        cls.runtime = git_json(snapshot, "localization/tw-edition/runtime.json")
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.manifest = {row["id"]: row for row in git_json(snapshot, "localization/manifest.json")["entries"]}
        cls.reviews = {key: git_json(snapshot, f"localization/reviews/{key}.json") for key in ARTICLES}
        cls.bodies = {key: git_bytes(snapshot, spec["path"]) for key, spec in ARTICLES.items()}
        cls.bundle = read(BUNDLE)
        cls.stage = read(STAGE)
        cls.coverage = read("localization/tw-edition/coverage.json")
        cls.register = read(REGISTER)

    def test_fixed_ids_remain_first_publications_and_recheck_history_is_append_only(self):
        baseline_manifest = {row["id"]: row for row in git_json(BASE, "localization/manifest.json")["entries"]}
        baseline_runtime = git_json(BASE, "localization/tw-edition/runtime.json")
        baseline_core_ids = [
            row["id"] for row in baseline_runtime["items"]
            if not row["id"].startswith("TW-NAV-")
        ]
        baseline_nav_ids = [
            row["id"] for row in baseline_runtime["items"]
            if row["id"].startswith("TW-NAV-")
        ]
        baseline_register = git_json(BASE, REGISTER)
        stage_revision = git_added_revision(STAGE)
        stage_register = git_json(stage_revision, REGISTER)
        current_core_ids = [
            row["id"] for row in self.runtime["items"]
            if not row["id"].startswith("TW-NAV-")
        ]
        current_nav_ids = [
            row["id"] for row in self.runtime["items"]
            if row["id"].startswith("TW-NAV-")
        ]
        self.assertEqual(current_core_ids[:len(baseline_core_ids)], baseline_core_ids)
        start = len(baseline_core_ids)
        self.assertEqual(current_core_ids[start:start + len(ARTICLES)], list(ARTICLES))
        # Later publications append to this historical snapshot.
        for item_id in current_core_ids[start + len(ARTICLES):]:
            entry = self.manifest[item_id]
            self.assertEqual(entry["status"], "verified")
            self.assertTrue(entry["target_path"] and entry["sources"])
        self.assertEqual(current_nav_ids[:len(baseline_nav_ids)], baseline_nav_ids)
        self.assertEqual(current_nav_ids, baseline_nav_ids)
        self.assertEqual(git_history.rewritten_revision(self.stage["baseline_main_sha"]), BASE)
        self.assertEqual(self.stage["article_ids"], list(ARTICLES))
        for key, spec in ARTICLES.items():
            with self.subTest(id=key):
                previous = baseline_manifest[key]
                self.assertEqual(
                    (previous["status"], previous["treatment"], previous["target_path"], previous["sources"]),
                    ("pending", "unclassified", None, []),
                )
                self.assertEqual(self.manifest[key]["upstream_commit"], previous["upstream_commit"])
                self.assertEqual(self.manifest[key]["upstream_text_sha256"], previous["upstream_text_sha256"])
                self.assertEqual(
                    (self.manifest[key]["status"], self.manifest[key]["treatment"], self.manifest[key]["verified_at"]),
                    ("verified", "taiwan_independent_rewrite", DATE),
                )
                self.assertEqual(self.manifest[key]["target_path"], spec["path"])
                self.assertEqual(self.manifest[key]["sources"], spec["source_ids"])
                self.assertIsNone(git_bytes(BASE, spec["path"]))
                self.assertIsNone(git_bytes(BASE, f"localization/reviews/{key}.json"))
        self.assertEqual(self.register["unpublished_core_inventory"], baseline_register["unpublished_core_inventory"])
        baseline_rechecks = baseline_register["substantive_rechecks"]
        current_rechecks = self.register["substantive_rechecks"]
        self.assertEqual(current_rechecks[:len(baseline_rechecks)], baseline_rechecks)
        appended = current_rechecks[len(baseline_rechecks):]
        self.assertTrue(appended)
        self.assertEqual(appended[0]["id"], "TW-01-032")
        self.assertEqual(appended[0]["reviewed_at"], "2026-12-13")
        self.assertTrue(all(row.get("reviewed_at") for row in appended))
        self.assertEqual(stage_register["substantive_rechecks"], baseline_rechecks)
        self.assertEqual(self.stage["counts_before"]["review_rechecks"], len(baseline_rechecks))
        self.assertEqual(
            self.stage["counts_after"]["review_rechecks"],
            len(stage_register["substantive_rechecks"]),
        )

    def test_body_runtime_review_bundle_and_hashes_are_bound(self):
        chapter = (ROOT / "locales/zh-TW/book/ch34/README.md").read_text(encoding="utf-8")
        listed = [int(n) for n in re.findall(r"TW-34-(\d{3})\.md", chapter)]
        self.assertEqual(len(listed), len(set(listed)), "章節目錄不可重複列出同一篇文章")
        self.assertEqual(listed, sorted(listed), "章節目錄須依固定條目 ID 排序")
        earlier_batch_ids = [1, 2, 3, 4, 5, 8, 12]
        self.assertEqual([number for number in listed if number in earlier_batch_ids], earlier_batch_ids)
        self.assertEqual(self.bundle["checked_at"], DATE)
        self.assertEqual({row[0] for row in self.bundle["sources"]}, NEW_SOURCE_IDS)
        bundle_hash = digest((ROOT / BUNDLE).read_bytes())
        self.assertEqual(self.stage["article_ids"], list(ARTICLES))
        self.assertEqual(len(self.stage["items"]), len(ARTICLES))
        stage_items = {row["id"]: row for row in self.stage["items"]}
        for key, spec in ARTICLES.items():
            with self.subTest(id=key):
                raw = self.bodies[key]
                body = raw.decode("utf-8")
                item = self.items[key]
                review = self.reviews[key]
                batch = stage_items[key]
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
                cleanup = audit._reader_copy_cleanup_for(ROOT, key, digest(raw), audit._reader_fields_sha256(item))
                if cleanup:
                    previous = audit.validate_reader_copy_cleanup_history(ROOT, cleanup, item)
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
                self.assertEqual(
                    {row["url"] for row in review["source_checks"]},
                    {self.sources[sid]["url"] for sid in spec["source_ids"]},
                )
                self.assertEqual(set(re.findall(r"\]\((https://[^)]+)\)", body)),
                                 {self.sources[sid]["url"] for sid in spec["source_ids"]})
                self.assertTrue(review["professional_review"]["required"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(review["professional_review"]["status"], "pending")
                self.assertTrue(review["unresolved_questions"])
                self.assertNotRegex(body, r"(批次摘要|AI協助|本次.{0,12}(?:審查|再審|核對)|CI\s*(?:成功|通過)|PR\s*#\d+|待專業審閱|fork管理)")

    def test_taiwan_medication_rules_and_frequency_limits(self):
        otc = self.bodies["TW-34-006"].decode("utf-8")
        self.assertIn("衛部藥製字第060479號", otc)
        self.assertIn("衛署藥製字第045016號產品則屬處方藥", otc)
        self.assertIn("一次自行用藥不超過14天", otc)
        self.assertIn("兩次自行使用療程至少間隔4個月", otc)
        self.assertIn("對奧美拉唑或同類藥品過敏", otc)
        self.assertIn("有吞嚥障礙或吞嚥困難", otc)
        self.assertIn("正在服用愛滋病毒治療藥物者不得使用", otc)
        self.assertIn("禁用情況", self.sources["tw34_tfda_omeprazole_otc_060479"]["supports"])
        self.assertIn("正在服用愛滋病毒治療藥物", self.sources["tw34_tfda_omeprazole_otc_060479"]["supports"])
        self.assertIn("不能換算個人風險", otc)

        cold = self.bodies["TW-34-007"].decode("utf-8")
        self.assertIn("第10節抗微生物劑於2026-11-23更新", cold)
        self.assertNotIn("PDF標示2026-11-23更新", cold)
        self.assertIn("不是讓民眾自行診斷的檢查表", cold)
        self.assertIn("分母為門診給藥案件", cold)
        self.assertIn("不能當作個人感染機率", cold)
        self.assertIn("不是自行診斷標準或刑罰規定", cold)

        headache = self.bodies["TW-34-009"].decode("utf-8")
        self.assertIn("1997年8月至1998年6月", headache)
        self.assertIn("3,377名15歲以上受訪者", headache)
        self.assertIn("37人符合當時較嚴格", headache)
        self.assertIn("2000年五所國中的7,900名12至14歲學生", headache)
        self.assertIn("只有6人符合", headache)
        self.assertIn("不是現行 ICHD-3 診斷", headache)
        self.assertEqual(len(self.reviews["TW-34-009"]["statistics_assessed"]), 2)
        adult = self.reviews["TW-34-009"]["statistics_assessed"][0]
        self.assertEqual(adult["denominator"], {"value": 3377, "unit": "名15歲以上受訪者"})
        self.assertIn("非目前全國代表性盛行率", adult["limitations"])

        alcohol = self.bodies["TW-34-011"].decode("utf-8")
        self.assertIn("沒有適用所有藥品的停藥後禁酒天數", alcohol)
        self.assertIn("至少一週避免飲酒", alcohol)
        self.assertIn("只適用於這項產品的仿單", alcohol)
        self.assertIn("沒有找到能以清楚事件定義和藥物暴露分母", alcohol)

    def test_sources_coverage_and_publication_state_match_live_data(self):
        baseline_source_ids = {row["id"] for row in git_json(BASE, "localization/tw-edition/runtime.json")["sources"]}
        current_source_ids = set(self.sources)
        self.assertEqual(self.stage["new_source_ids"], [row[0] for row in self.bundle["sources"]])
        self.assertEqual(self.stage["reused_source_ids"], ["ch01_nfa_ambulance_use_guide_2018"])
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
        stage_revision = git_added_revision(STAGE)
        stage_coverage = git_json(stage_revision, "localization/tw-edition/coverage.json")
        self.assertEqual(after["manifest_entries"], before["manifest_entries"])
        self.assertEqual(after["verified_core_entries"], before["verified_core_entries"] + 4)
        self.assertEqual(after["runtime_items"], before["runtime_items"] + 4)
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["source_registry"], before["source_registry"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["coverage_json_files"], before["coverage_json_files"] + 6)
        self.assertEqual(after["review_rechecks"], before["review_rechecks"])
        self.assertEqual(stage_coverage["json_files_checked"], after["coverage_json_files"])
        self.assertEqual(stage_coverage["registry_sources"], after["source_registry"])
        self.assertEqual(self.coverage["unresolved_reference_occurrences"], after["unresolved_reference_occurrences"])
        self.assertFalse(after["publication_ready"])


if __name__ == "__main__":
    unittest.main()
