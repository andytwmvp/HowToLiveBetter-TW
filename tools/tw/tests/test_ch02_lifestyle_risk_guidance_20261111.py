"""第2章五篇生活風險指引的正文、來源、統計、草稿保全及閱讀入口契約。"""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from ci_language_policy import audit_drafts
from retroactive_audit import assert_preserved_or_rechecked
from reader_copy_test_support import assert_body_version_matches_review_or_cleanup
from recheck_history_assertions import (
    assert_chapter_entries_preserved_or_rechecked,
    assert_manifest_preserved_or_reader_title_cleanup,
)
from review_contract import ROOT, validate_runtime
from source_bundle_test_support import source_bundle_ids_added_since


BASE = "50b6267821129b8db0d366ac93ba1729d93ff148"
DATE = "2026-11-11"
DUE = "2027-02-11"
BATCH_PATH = "localization/ch02-lifestyle-risk-guidance-20261111.json"
SOURCE_PATH = "localization/tw-edition/sources/ch02-lifestyle-risk-guidance-20261111.json"
ITEM_IDS = ("TW-02-028", "TW-02-030", "TW-02-032", "TW-02-039", "TW-02-042")
PRIOR_DRAFT_HASHES = {
    "TW-02-028": "dd7f36a797b897618d4c266c88650ae24a132036b00e96733a97a80dcc848e21",
    "TW-02-030": "50b52af5f08e460feda157c3b2703b85587bf7e2a42d08cde5ead06dd18f20be",
    "TW-02-032": "ee0bc517312f78c189a6e96d27f4e8dd616f72cbfc8ccd9cdb2b3b5d9d18a7ea",
    "TW-02-039": "6951f635b900aeb64412f45c7aadb5e0fb90da26bf0737c7d7a420bcbadc2491",
    "TW-02-042": "ba87799b4f088222ba1141a6fb3492d166b2df2a6e2306ac2b028d7f0bfdf58a",
}
PRIOR_STRUCTURED_HASHES = {
    "TW-02-028": "abf3fd264c725ca3617ce12c83037a10167d39193c3f4f3c898d1c7c3d3b4bc9",
    "TW-02-030": "15a7a0ad1d53e3fbea5d4513773e104f9d957b4012b389a1e015cbd84d7163aa",
    "TW-02-032": "29e1651d0607d868fc973fa472ee9eaaa615f40dcc57e90f96a7232c7083e482",
    "TW-02-039": "6b3f156898871785ad21db7968ee4ab790ae3d31b7065bb5458a3bd54728443a",
    "TW-02-042": "753ef26d44d39ea22b01fc556db7d08d5af0e630eac8fd8713db909e1b6056aa",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def json_at(revision, path):
    return json.loads(subprocess.check_output(
        ["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT, text=True
    ))


class Chapter2LifestyleRiskGuidanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.manifest = {
            row["id"]: row for row in read_json("localization/manifest.json")["entries"]
        }
        cls.reviews = {
            item_id: read_json(f"localization/reviews/{item_id}.json")
            for item_id in ITEM_IDS
        }
        cls.batch = read_json(BATCH_PATH)
        cls.batch_items = {row["id"]: row for row in cls.batch["items"]}
        cls.bundle = read_json(SOURCE_PATH)
        cls.coverage = read_json("localization/tw-edition/coverage.json")
        cls.register = read_json("localization/retroactive-review-register-20261019.json")
        cls.chapter_readme = (ROOT / "locales/zh-TW/book/ch02/README.md").read_text(encoding="utf-8")
        cls.base_runtime = json_at(BASE, "localization/tw-edition/runtime.json")
        cls.base_manifest = json_at(BASE, "localization/manifest.json")
        cls.base_coverage = json_at(BASE, "localization/tw-edition/coverage.json")
        cls.base_register = json_at(BASE, "localization/retroactive-review-register-20261019.json")
        cls.base_drafts = subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/chapters/02.json"], cwd=ROOT
        )

    def test_runtime_manifest_reviews_sources_and_hashes_match(self):
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual((self.batch["reviewed_at"], self.batch["review_due_at"]), (DATE, DUE))
        self.assertEqual(set(self.batch_items), set(ITEM_IDS))
        self.assertEqual(self.bundle["checked_at"], DATE)
        self.assertEqual(len(self.batch["new_source_ids"]), 21)
        self.assertTrue(self.batch["professional_review"]["required"])
        self.assertFalse(self.batch["professional_review"]["obtained"])

        base_source_ids = {row["id"] for row in self.base_runtime["sources"]}
        current_source_ids = {row["id"] for row in self.runtime["sources"]}
        newly_added_ids = current_source_ids - base_source_ids
        self.assertEqual(
            newly_added_ids,
            source_bundle_ids_added_since(ROOT, BASE),
        )
        bundled = {row[0]: row for row in self.bundle["sources"]}
        self.assertEqual(set(bundled), set(self.batch["new_source_ids"]))
        # 119 information was already registered and is reused rather than duplicated.
        self.assertNotIn("tw02_nfa_emergency_119", self.batch["new_source_ids"])
        self.assertIn("tw02_nfa_emergency_119", self.items["TW-02-030"]["source_ids"])

        for item_id in ITEM_IDS:
            with self.subTest(item_id=item_id):
                item = self.items[item_id]
                entry = self.manifest[item_id]
                review = self.reviews[item_id]
                batch_item = self.batch_items[item_id]
                body_path = ROOT / entry["target_path"]
                body_bytes = body_path.read_bytes()
                body = body_bytes.decode("utf-8")
                digest = hashlib.sha256(body_bytes).hexdigest()
                later_rechecks = [
                    row for row in self.register["substantive_rechecks"]
                    if row["id"] == item_id and row["reviewed_at"] > DATE
                ]
                latest_recheck = later_rechecks[-1] if later_rechecks else None
                effective_review_date = latest_recheck["reviewed_at"] if latest_recheck else DATE
                expected_review_record = latest_recheck or batch_item

                self.assertEqual(entry["status"], "verified")
                self.assertEqual(entry["treatment"], "taiwan_independent_rewrite")
                self.assertEqual(entry["verified_at"], effective_review_date)
                self.assertEqual(entry["target_path"], item["target_path"])
                self.assertEqual(entry["sources"], item["source_ids"])
                self.assertEqual(item["body"], body)
                self.assertEqual(item["review_status"], "source_checked")
                self.assertEqual(item["reviewed_at"], effective_review_date)
                self.assertEqual(item["review_due_at"], expected_review_record["review_due_at"] if latest_recheck else DUE)
                self.assertEqual(review["target_path"], entry["target_path"])
                self.assertEqual(review["target_sha256"], digest)
                cleanup = review.get("reader_copy_cleanup")
                if cleanup and cleanup.get("after_sha256") == digest:
                    self.assertEqual(review["source_reviewed_sha256"], cleanup["before_sha256"])
                else:
                    self.assertEqual(review["source_reviewed_sha256"], expected_review_record["after_sha256"])
                assert_body_version_matches_review_or_cleanup(
                    self, item_id, expected_review_record["after_sha256"], digest
                )
                self.assertIsNone(batch_item["before_sha256"])
                self.assertEqual(review["prior_chapter_draft_sha256"], PRIOR_DRAFT_HASHES[item_id])
                self.assertEqual(batch_item["prior_chapter_draft_sha256"], PRIOR_DRAFT_HASHES[item_id])
                self.assertEqual(review["prior_structured_draft_sha256"], PRIOR_STRUCTURED_HASHES[item_id])
                self.assertEqual(batch_item["prior_structured_draft_sha256"], PRIOR_STRUCTURED_HASHES[item_id])
                self.assertIsNone(review["prior_structured_draft_review"])
                self.assertEqual(review["source_ids"], item["source_ids"])
                if latest_recheck:
                    self.assertEqual(later_rechecks[0]["previous_source_ids"], batch_item["source_ids"])
                    self.assertEqual(review["source_checks"], latest_recheck["source_checks"])
                    self.assertEqual(review["statistics_assessed"], latest_recheck["statistics_assessed"])
                else:
                    self.assertEqual(batch_item["source_ids"], item["source_ids"])
                    self.assertEqual(review["source_checks"], batch_item["source_checks"])
                    self.assertEqual(review["statistics_assessed"], batch_item["statistics_assessed"])
                self.assertEqual(review["professional_review"]["required"], True)
                self.assertEqual(review["professional_review"]["obtained"], False)

                body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", body))
                expected_urls = {self.sources[sid]["url"] for sid in item["source_ids"]}
                self.assertEqual(body_urls, expected_urls)
                self.assertEqual({row["url"] for row in review["source_checks"]}, expected_urls)
                self.assertEqual({row["source_id"] for row in review["source_checks"]}, set(item["source_ids"]))
                for source_id in item["source_ids"]:
                    self.assertTrue(self.sources[source_id]["accessed_at"] <= effective_review_date)
                    if source_id in bundled:
                        current_source_record = [
                            self.sources[source_id][key]
                            for key in ("id", "title", "url", "supports")
                        ]
                        # Later source evidence may refine what a source supports;
                        # keep the original bundle as history and check identity
                        # against the current registry here. Current claim support
                        # is validated by each item's live review record.
                        self.assertEqual(bundled[source_id][:3], current_source_record[:3])

                self.assertTrue(batch_item["frequency_assessment"])
                for statistic in review["statistics_assessed"]:
                    for key in (
                        "period", "geographic_scope", "population", "numerator", "denominator",
                        "event_definition", "data_type", "limitations", "source_ids",
                    ):
                        self.assertTrue(statistic[key], (item_id, statistic.get("topic"), key))
                    self.assertTrue(set(statistic["source_ids"]).issubset(item["source_ids"]))
                self.assertNotRegex(
                    body,
                    r"(批次摘要|AI協助|本次.{0,12}(?:審查|再審|核對)|CI\s*(?:成功|通過)|PR\s*#\d+|待專業審閱|fork管理)",
                )
                self.assertEqual(self.chapter_readme.count(f"{item_id}.md"), 1)

    def test_statistics_taiwan_context_and_legal_dates_are_distinguished(self):
        hot_drinks = self.items["TW-02-030"]["body"]
        bmi = self.items["TW-02-032"]["body"]
        night_work = self.items["TW-02-039"]["body"]
        kitchen = self.items["TW-02-042"]["body"]
        self.assertIn("高於攝氏65度", hot_drinks)
        self.assertIn("第2A類", hot_drinks)
        self.assertIn("流動冷水沖洗15至30分鐘", hot_drinks)
        self.assertIn("51.3%", bmi)
        self.assertIn("55歲以上原住民及35歲以上罹患小兒麻痺者", bmi)
        self.assertIn("每案補助880元", bmi)
        self.assertIn("8.5%", night_work)
        self.assertIn("2028年1月1日施行", night_work)
        self.assertIn("第2條所列「長期夜間工作」定義自2026年7月1日施行", night_work)
        self.assertNotIn("不得因此解僱、調職、不給付停止作業期間工資", night_work)
        self.assertIn("相對風險（RR）估計為1.13", night_work)
        self.assertIn("不是夜班造成心血管疾病或事故的發生率", night_work)
        self.assertIn("0800-068580", night_work)
        self.assertIn("脂肪分佈", bmi)
        self.assertIn("超過95%", kitchen)
        self.assertIn("不代表每個家庭都能達到相同數字", kitchen)

        bmi_stats = self.reviews["TW-02-032"]["statistics_assessed"]
        night_stats = self.reviews["TW-02-039"]["statistics_assessed"]
        hpa_bmi_stat = next(row for row in bmi_stats if row["value"] == "51.3%")
        self.assertIn("2019至2024年", hpa_bmi_stat["period"])
        self.assertEqual(night_stats[0]["value"], "8.5%")
        self.assertEqual(night_stats[1]["value"]["relative_risk"], 1.13)
        self.assertEqual(night_stats[2]["value"]["relative_risk"], 1.27)
        self.assertEqual(night_stats[3]["value"]["mortality_RR_per_5_years"], 1.05)
        self.assertIn("不是2026年每位成人的個別測量結果", bmi)
        self.assertIn("不是夜班造成心血管疾病或事故的發生率", night_work)
        # The 2026-11-11 batch had no topic-specific statistics for this item.
        # A later, hash-linked recheck restored the original research question.
        self.assertEqual(self.batch_items["TW-02-028"]["statistics_assessed"], [])
        self.assertEqual(
            self.reviews["TW-02-028"]["statistics_assessed"],
            next(row for row in self.register["substantive_rechecks"]
                 if row["id"] == "TW-02-028" and row["reviewed_at"] > DATE)["statistics_assessed"],
        )
        self.assertEqual(self.batch_items["TW-02-030"]["statistics_assessed"], [])
        latest_hot_drink_recheck = next(
            row for row in self.register["substantive_rechecks"]
            if row["id"] == "TW-02-030" and row["reviewed_at"] > DATE
        )
        self.assertEqual(
            self.reviews["TW-02-030"]["statistics_assessed"],
            latest_hot_drink_recheck["statistics_assessed"],
        )
        self.assertEqual(self.reviews["TW-02-042"]["statistics_assessed"], [])

    def test_existing_content_drafts_sources_and_review_history_are_preserved(self):
        current_runtime = {row["id"]: row for row in self.runtime["items"]}
        for old_item in self.base_runtime["items"]:
            assert_preserved_or_rechecked(
                self, old_item, current_runtime[old_item["id"]]
            )

        current_sources = {row["id"]: row for row in self.runtime["sources"]}
        for old_source in self.base_runtime["sources"]:
            self.assertEqual(current_sources[old_source["id"]], old_source)

        for field in (
            "substantive_rechecks",
            "draft_substantive_rechecks",
            "reader_copy_cleanups",
        ):
            current_rows = self.register.get(field, [])
            baseline_rows = self.base_register.get(field, [])
            self.assertGreaterEqual(len(current_rows), len(baseline_rows), field)
            self.assertEqual(current_rows[:len(baseline_rows)], baseline_rows, field)

        structured = ROOT / "localization/tw-edition/chapters/02.json"
        base_chapter = json.loads(self.base_drafts)
        current_chapter = json.loads(structured.read_bytes())
        old_rows = {row[0]: row for row in base_chapter["entries"]}
        rows = {row[0]: row for row in current_chapter["entries"]}
        assert_chapter_entries_preserved_or_rechecked(
            self,
            chapter_number=2,
            baseline_entries=base_chapter["entries"],
            current_entries=current_chapter["entries"],
            baseline_items={row["id"]: row for row in self.base_runtime["items"]},
            current_items={row["id"]: row for row in self.runtime["items"]},
            baseline_rechecks=self.base_register["substantive_rechecks"],
            current_rechecks=self.register["substantive_rechecks"],
        )
        self.assertIn("日本研究有觀察到死亡率關聯", rows[25][1])
        self.assertIn("日本研究探討心血管與健康老化", rows[36][1])
        self.assertIn("生淡水魚的中華肝吸蟲風險", rows[47][1])
        for item_id, expected in PRIOR_STRUCTURED_HASHES.items():
            number = int(item_id[-3:])
            if item_id == "TW-02-030":
                # Preserve the 2026-11-11 draft snapshot while validating the
                # later, hash-linked topic-fidelity revision separately.
                baseline_compact = json.dumps(
                    old_rows[number], ensure_ascii=False, separators=(",", ":")
                ).encode("utf-8")
                self.assertEqual(hashlib.sha256(baseline_compact).hexdigest(), expected)
                self.assertEqual(rows[number][1], self.items[item_id]["title"])
                later = [r for r in self.register["substantive_rechecks"]
                         if r["id"] == item_id and r["reviewed_at"] > "2026-11-20"]
                snapshot = self.items[item_id]
                if later:
                    prior_runtime = json_at(later[0]["prior_revision"], "localization/tw-edition/runtime.json")
                    snapshot = next(i for i in prior_runtime["items"] if i["id"] == item_id)
                self.assertEqual(rows[number][5].split(), snapshot["source_ids"])
                continue
            compact = json.dumps(
                rows[number], ensure_ascii=False, separators=(",", ":")
            ).encode("utf-8")
            self.assertEqual(hashlib.sha256(compact).hexdigest(), expected)

        base_manifest = {row["id"]: row for row in self.base_manifest["entries"]}
        self.assertEqual(set(self.manifest), set(base_manifest))
        for item_id, old_entry in base_manifest.items():
            expected = dict(old_entry)
            current_item = current_runtime.get(item_id)
            if current_item is not None:
                if old_entry["status"] != "verified":
                    expected["status"] = "verified"
                    expected["treatment"] = "taiwan_independent_rewrite"
                    expected["target_path"] = current_item["target_path"]
                source_ids = current_item["source_ids"]
                if old_entry["sources"] and old_entry["sources"][0].startswith("http"):
                    expected["sources"] = [
                        self.sources[source_id]["url"] for source_id in source_ids
                    ]
                else:
                    expected["sources"] = source_ids
                expected["verified_at"] = current_item["reviewed_at"]
            assert_manifest_preserved_or_reader_title_cleanup(
                self, expected, self.manifest[item_id], current_item, root=ROOT
            )

    def test_coverage_counts_match_batch_and_publication_remains_blocked(self):
        before = self.batch["counts_before"]
        after = self.batch["counts_after"]
        live = audit_drafts()
        self.assertEqual(before, {
            "core_reviewed": sum(row["status"] == "verified" for row in self.base_manifest["entries"]),
            "runtime_items": len(self.base_runtime["items"]),
            "runtime_sources": len(self.base_runtime["sources"]),
            "source_registry": self.base_coverage["registry_sources"],
            "json_files_checked": self.base_coverage["json_files_checked"],
            "substantive_rechecks": len(self.base_register["substantive_rechecks"]),
        })
        self.assertEqual(after["core_reviewed"], before["core_reviewed"] + len(ITEM_IDS))
        self.assertEqual(after["runtime_items"], before["runtime_items"] + len(ITEM_IDS))
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + len(self.batch["new_source_ids"]))
        self.assertEqual(after["source_registry"], before["source_registry"] + len(self.batch["new_source_ids"]))
        self.assertEqual(after["json_files_checked"], before["json_files_checked"] + len(ITEM_IDS) + 2)
        self.assertEqual(after["substantive_rechecks"], before["substantive_rechecks"])
        self.assertEqual(after["publication_ready"], False)
        self.assertEqual(self.coverage, live)
        self.assertEqual(self.coverage["core_reviewed_entries"], live["core_reviewed_entries"])
        self.assertGreaterEqual(self.coverage["publication_completed_entries"], after["core_reviewed"])
        self.assertGreaterEqual(len(self.runtime["items"]), after["runtime_items"])
        self.assertGreaterEqual(len(self.runtime["sources"]), after["runtime_sources"])
        self.assertGreaterEqual(self.coverage["registry_sources"], after["source_registry"])
        self.assertGreaterEqual(self.coverage["json_files_checked"], after["json_files_checked"])
        self.assertFalse(self.coverage["publication_ready"])


if __name__ == "__main__":
    unittest.main()
