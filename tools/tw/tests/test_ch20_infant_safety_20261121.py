"""第20章嬰兒安全初次發布與後續實質再審契約。"""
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
import retroactive_audit as audit
from ci_language_policy import audit_drafts
from recheck_history_assertions import assert_recheck_records_match_prior_runtime
from review_contract import publication_report, validate_runtime
from source_bundle_test_support import source_bundle_ids_added_since

BASE = "9617ff7a08f6c4b6499bcec31e19aa65252dd8a2"
# This contract covers the original publication and December 6 rechecks.
PUBLICATION_SNAPSHOT = "8b6c7a585b54e5af3f20743bb10cb5e0678e10a9"
DATE = "2026-11-21"
DUE = "2027-02-21"
REGISTER = "localization/retroactive-review-register-20261019.json"
BUNDLE = "localization/tw-edition/sources/ch20-infant-safety-20261121.json"
STAGE = "localization/ch20-infant-safety-20261121.json"
RECHECK_STAGE = "localization/ch20-infant-safety-recheck-20261206.json"
RECHECK_BUNDLE = "localization/tw-edition/sources/ch20-infant-safety-recheck-20261206.json"
ARTICLES = {
    "TW-20-001": {"title": "嬰兒每次睡覺都仰睡，使用平坦堅實且淨空的睡眠空間", "path": "locales/zh-TW/book/ch20/TW-20-001.md", "sources": ["tw20_hpa_safe_sleep_5steps", "tw20_hpa_safe_sleep_5ng", "tw20_mohw_child_death_review"]},
    "TW-20-002": {"title": "新生兒B型肝炎疫苗，依台灣時程在出生後儘速接種", "path": "locales/zh-TW/book/ch20/TW-20-002.md", "sources": ["tw20_cdc_schedule_11509", "tw20_cdc_hepb_vaccine", "tw20_cdc_hbig_eligibility", "tw20_cdc_hbig_qna"]},
    "TW-20-005": {"title": "沖泡嬰兒配方奶粉，遵照標示並注意70°C與保存時間", "path": "locales/zh-TW/book/ch20/TW-20-005.md", "sources": ["tw20_hpa_formula_preparation", "tw20_hpa_newborn_feeding", "tw20_vghtc_formula_guide_2026"]},
    "TW-20-008": {"title": "未滿3個月嬰兒發燒，儘速到醫院接受評估", "path": "locales/zh-TW/book/ch20/TW-20-008.md", "sources": ["tw20_hpa_infant_health", "tw34_pids_fever_2019"]},
    "TW-20-009": {"title": "寶寶哭鬧時先求援，絕不劇烈搖晃或拋接", "path": "locales/zh-TW/book/ch20/TW-20-009.md", "sources": ["tw20_hpa_infant_health", "tw20_hpa_no_shake", "tw20_mohw_3hearts", "tw20_hpa_calm_baby"]},
    "TW-20-013": {"title": "新生兒黃疸要看精神、吃奶與大便顏色，異常時儘速就醫", "path": "locales/zh-TW/book/ch20/TW-20-013.md", "sources": ["tw20_hpa_stool_color_2026", "tw20_hpa_jaundice_care", "tw20_hpa_jaundice_leaflet_2019"]},
}
NEW_SOURCE_IDS = {sid for item in ARTICLES.values() for sid in item["sources"]} - {"tw34_pids_fever_2019"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    result = subprocess.run(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT, capture_output=True)
    return result.stdout if result.returncode == 0 else None


def sha(raw):
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class Chapter20InfantSafetyPublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        validate_runtime()
        cls.runtime = json.loads(git_bytes(PUBLICATION_SNAPSHOT, "localization/tw-edition/runtime.json"))
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.manifest = {row["id"]: row for row in json.loads(git_bytes(PUBLICATION_SNAPSHOT, "localization/manifest.json"))["entries"]}
        cls.reviews = {key: json.loads(git_bytes(PUBLICATION_SNAPSHOT, f"localization/reviews/{key}.json")) for key in ARTICLES}
        cls.articles = {key: git_bytes(PUBLICATION_SNAPSHOT, spec["path"]) for key, spec in ARTICLES.items()}
        cls.bodies = {key: raw.decode("utf-8") for key, raw in cls.articles.items()}
        cls.bundle = read(BUNDLE)
        cls.stage = read(STAGE)
        cls.recheck_stage = read(RECHECK_STAGE)
        cls.recheck_bundle = read(RECHECK_BUNDLE)
        cls.coverage = json.loads(git_bytes(PUBLICATION_SNAPSHOT, "localization/tw-edition/coverage.json"))
        cls.register = json.loads(git_bytes(PUBLICATION_SNAPSHOT, REGISTER))
        cls.batch_items = {row["id"]: row for row in cls.stage["items"]}

    def test_fixed_ids_and_first_publication_preserve_history(self):
        self.assertEqual(git_history.rewritten_revision(self.stage["baseline_main_sha"]), BASE)
        baseline_manifest = {row["id"]: row for row in json.loads(git_bytes(BASE, "localization/manifest.json"))["entries"]}
        baseline_runtime = json.loads(git_bytes(BASE, "localization/tw-edition/runtime.json"))
        baseline_register = json.loads(git_bytes(BASE, REGISTER))
        for key, spec in ARTICLES.items():
            old = baseline_manifest[key]
            self.assertEqual((old["status"], old["target_path"], old["sources"]), ("pending", None, []))
            self.assertIsNone(git_bytes(BASE, spec["path"]))
            current = self.manifest[key]
            self.assertEqual((current["status"], current["treatment"]), ("verified", "taiwan_independent_rewrite"))
            self.assertEqual((current["upstream_commit"], current["upstream_text_sha256"]), (old["upstream_commit"], old["upstream_text_sha256"]))
            self.assertEqual(current["target_path"], spec["path"])
            self.assertEqual(current["verified_at"], self.reviews[key]["reviewed_at"])
            item_rechecks = [row for row in self.register["substantive_rechecks"] if row["id"] == key]
            if item_rechecks:
                latest = item_rechecks[-1]
                self.assertEqual(latest["previous_source_ids"], spec["sources"])
                self.assertEqual(current["sources"], latest["source_ids"])
            else:
                self.assertEqual((current["verified_at"], current["sources"]), (DATE, spec["sources"]))
        self.assertEqual(self.register["unpublished_core_inventory"], baseline_register["unpublished_core_inventory"])
        baseline_rechecks = baseline_register["substantive_rechecks"]
        current_rechecks = self.register["substantive_rechecks"]
        self.assertEqual(current_rechecks[:len(baseline_rechecks)], baseline_rechecks)
        baseline_cleanups = baseline_register["reader_copy_cleanups"]
        current_cleanups = self.register["reader_copy_cleanups"]
        self.assertEqual(current_cleanups[:len(baseline_cleanups)], baseline_cleanups)
        self.assertEqual(self.stage["counts_before"]["review_rechecks"], len(baseline_rechecks))
        self.assertEqual(
            self.stage["counts_after"]["review_rechecks"],
            self.stage["counts_before"]["review_rechecks"],
        )
        self.assertGreaterEqual(len(current_rechecks), self.stage["counts_after"]["review_rechecks"])
        current_items = {row["id"]: row for row in self.runtime["items"]}
        baseline_items = {row["id"]: row for row in baseline_runtime["items"]}
        later_rechecks = current_rechecks[len(baseline_rechecks):]
        changed_ids = {
            key for key, old in baseline_items.items()
            if current_items[key] != old
        }
        authorized_rechecks = {row["id"] for row in later_rechecks if row["id"] in baseline_items}
        later_cleanups = current_cleanups[len(baseline_cleanups):]
        authorized_copy_cleanups = {
            row["id"] for row in later_cleanups
            if row.get("transform") in {"reader_copy_cleanup_v5", "reader_copy_cleanup_v6"}
            and row["id"] in baseline_items
        }
        self.assertEqual(changed_ids, authorized_rechecks | authorized_copy_cleanups)
        for key in changed_ids:
            records = [row for row in later_rechecks if row["id"] == key]
            if records:
                assert_recheck_records_match_prior_runtime(self, records, root=ROOT)
            else:
                self.assertTrue(
                    any(row["id"] == key for row in later_cleanups),
                    f"{key} 缺少新增實質再審或文字校正紀錄",
                )
            audit.assert_preserved_or_rechecked(self, baseline_items[key], current_items[key])
        self.assertTrue(set(ARTICLES).issubset(current_items))
        self.assertGreaterEqual(len(self.runtime["items"]), len(baseline_runtime["items"]) + len(ARTICLES))
        baseline_source_ids = [row["id"] for row in baseline_runtime["sources"]]
        self.assertEqual([self.sources[source_id] for source_id in baseline_source_ids], baseline_runtime["sources"])
        self.assertTrue(NEW_SOURCE_IDS.issubset(set(self.sources) - set(baseline_source_ids)))
        self.assertGreaterEqual(len(self.runtime["sources"]), len(baseline_runtime["sources"]) + len(NEW_SOURCE_IDS))
        self.assertEqual(self.stage["counts_before"]["review_rechecks"], len(baseline_register["substantive_rechecks"]))
        self.assertEqual(self.stage["counts_after"]["review_rechecks"], self.stage["counts_before"]["review_rechecks"])

    def test_markdown_runtime_reviews_sources_and_hashes_match(self):
        base_runtime = json.loads(git_bytes(BASE, "localization/tw-edition/runtime.json"))
        base_ids = [row["id"] for row in base_runtime["items"]]
        current_ids = [row["id"] for row in self.runtime["items"]]
        self.assertEqual([key for key in current_ids if key in set(base_ids)], base_ids)
        chapter = (ROOT / "locales/zh-TW/book/ch20/README.md").read_text(encoding="utf-8")
        index = (ROOT / "locales/zh-TW/README.md").read_text(encoding="utf-8")
        chapter_ids = [int(n) for n in re.findall(r"TW-20-(\d{3})\.md", chapter)]
        earlier_batch_ids = [1, 2, 5, 8, 9, 13]
        self.assertTrue(set(earlier_batch_ids).issubset(chapter_ids))
        self.assertEqual([number for number in chapter_ids if number in set(earlier_batch_ids)], earlier_batch_ids)
        self.assertEqual(index.count("[第20章：新生兒與嬰兒照護](book/ch20/README.md)"), 1)
        for key, spec in ARTICLES.items():
            with self.subTest(id=key):
                body, digest = self.bodies[key], sha(self.articles[key])
                item, entry, review, batch = self.items[key], self.manifest[key], self.reviews[key], self.batch_items[key]
                item_rechecks = [row for row in self.register["substantive_rechecks"] if row["id"] == key]
                self.assertEqual(item["body"], body)
                self.assertEqual(item["title"], re.search(r"^# (.+)$", body, re.MULTILINE).group(1))
                self.assertEqual((item["target_path"], item["source_ids"], item["review_status"]), (spec["path"], entry["sources"], "source_checked"))
                self.assertEqual((item["reviewed_at"], item["review_due_at"]), (review["reviewed_at"], review["review_due_at"]))
                self.assertEqual(entry["verified_at"], review["reviewed_at"])
                self.assertEqual((review["target_sha256"], review["source_reviewed_sha256"], review["after_sha256"]), (digest, digest, digest))
                self.assertEqual((batch["after_sha256"], batch["target_sha256"]), (sha(batch["body"]), sha(batch["body"])))
                self.assertEqual(batch["source_ids"], spec["sources"])
                self.assertEqual(sha(batch["body"]), batch["after_sha256"])
                self.assertEqual(review["source_bundle_sha256"], sha((ROOT / review["source_bundle_path"]).read_bytes()))
                self.assertEqual(review["source_ids"], item["source_ids"])
                if item_rechecks:
                    latest = item_rechecks[-1]
                    self.assertEqual(latest["before_sha256"], sha(batch["body"]))
                    # Recheck records may retain a digest without duplicating the body.
                    self.assertEqual(latest["after_sha256"], digest)
                    if "body" in latest:
                        self.assertEqual(latest["body"], body)
                else:
                    self.assertEqual(review["reviewed_at"], DATE)
                    self.assertEqual(body, batch["body"])
                self.assertTrue(review["professional_review"]["required"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertTrue(review["professional_review"].get("scope") or review["professional_review"].get("specialties"))
                self.assertTrue(review["unresolved_questions"])
                self.assertEqual({row["source_id"] for row in review["source_checks"]}, set(item["source_ids"]))
                self.assertEqual({url for url in re.findall(r"\]\((https://[^)]+)\)", body)}, {self.sources[sid]["url"] for sid in item["source_ids"]})
                self.assertNotRegex(body, r"(批次摘要|AI協助|本次.{0,12}(?:審查|再審|核對)|CI\s*(?:成功|通過)|PR\s*#\d+|待專業審閱|fork管理)")

    def test_taiwan_safety_content_frequency_and_topic_fidelity(self):
        safe = self.bodies["TW-20-001"]
        self.assertIn("仰睡", safe)
        self.assertIn("同室不同床", safe)
        self.assertIn("不是所有嬰兒的出生世代或睡眠暴露調查", safe)
        stat = self.reviews["TW-20-001"]["statistics_assessed"]
        self.assertEqual([(x["numerator"], x["denominator"]) for x in stat], [(43, 344), (41, 344)])
        self.assertTrue(all("睡眠暴露" in x["limitations"] for x in stat))
        vaccine = self.bodies["TW-20-002"]
        self.assertIn("出生24小時內", vaccine)
        self.assertIn("未滿600公克", vaccine)
        self.assertIn("出生劑次不列入後續完整3劑", vaccine)
        formula = self.bodies["TW-20-005"]
        self.assertRegex(formula, r"(?:水溫至少|不低於)70°C")
        self.assertIn("兩小時", formula)
        fever = self.bodies["TW-20-008"]
        self.assertIn("應儘速接受醫療評估", fever)
        crying = self.bodies["TW-20-009"]
        self.assertIn("TW-20-001.md", crying)
        jaundice = self.bodies["TW-20-013"]
        self.assertIn("第14天", jaundice)
        self.assertIn("1至6號", jaundice)
        for key, review in self.reviews.items():
            self.assertTrue(review["frequency_assessment"])
            self.assertTrue(review["limits"])
            if key == "TW-20-009":
                study = review["statistics_assessed"][0]
                self.assertEqual(study["value"], {"窄定義": 18.7, "廣定義": 20.0})
                self.assertEqual(study["numerator"], {"窄定義病例": 356, "廣定義病例": 381})
                self.assertIsNone(study["denominator"])
                self.assertIn("2006-01-01至2015-12-31", study["period"])
            elif key == "TW-20-008":
                frequency = review["statistics_assessed"][0]
                self.assertEqual(frequency["kind"], "frequency_not_estimated")
                self.assertIsNone(frequency["numerator"])
                self.assertIsNone(frequency["denominator"])
            elif key == "TW-20-005":
                frequency, foreign = review["statistics_assessed"]
                self.assertEqual(frequency["kind"], "frequency_not_estimated")
                self.assertEqual(frequency["geographic_scope"], "台灣全國")
                self.assertIsNone(frequency["numerator"])
                self.assertIsNone(frequency["denominator"])
                self.assertEqual(foreign["kind"], "foreign_statistic_excluded")
                self.assertIn("美國", foreign["geographic_scope"])
                self.assertIsNone(foreign["denominator"])
                self.assertIn("不拿來推估台灣風險", foreign["limitations"])
            elif key != "TW-20-001":
                self.assertEqual(review["statistics_assessed"], [])

    def test_new_source_bundle_coverage_and_counts_are_live(self):
        self.assertEqual(self.bundle["checked_at"], DATE)
        self.assertEqual({row[0] for row in self.bundle["sources"]}, NEW_SOURCE_IDS)
        base_runtime = json.loads(git_bytes(BASE, "localization/tw-edition/runtime.json"))
        base_source_ids = {row["id"] for row in base_runtime["sources"]}
        self.assertIn("tw34_pids_fever_2019", base_source_ids)
        self.assertTrue(NEW_SOURCE_IDS.issubset(set(self.sources) - base_source_ids))
        self.assertTrue(NEW_SOURCE_IDS.issubset(source_bundle_ids_added_since(ROOT, BASE)))
        bundled = {row[0]: row for row in self.bundle["sources"]}
        for sid in NEW_SOURCE_IDS:
            source = self.sources[sid]
            self.assertEqual(bundled[sid], [source["id"], source["title"], source["url"], source["supports"]])
        live_coverage = read("localization/tw-edition/coverage.json")
        self.assertEqual(live_coverage, audit_drafts())
        self.assertFalse(self.coverage["publication_ready"])
        self.assertEqual(self.coverage["publication_completed_entries"], sum(
            row["status"] in ("verified", "not_applicable") for row in self.manifest.values()
        ))
        live_report = publication_report()
        self.assertEqual(live_coverage["publication_completed_entries"], live_report["publication_completed_entries"])
        self.assertTrue(set(ARTICLES).isdisjoint({row.split(":")[0] for row in self.coverage["publication_blockers"]}))
        before, after = self.stage["counts_before"], self.stage["counts_after"]
        self.assertEqual(after["manifest_entries"], before["manifest_entries"])
        self.assertEqual(after["verified_core_entries"], before["verified_core_entries"] + len(ARTICLES))
        self.assertEqual(after["runtime_items"], before["runtime_items"] + len(ARTICLES))
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["source_registry"], before["source_registry"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["coverage_json_files"], before["coverage_json_files"] + len(ARTICLES) + 2)
        self.assertEqual(after["review_rechecks"], before["review_rechecks"])
        self.assertFalse(after["publication_ready"])

    def test_20261206_substantive_rechecks_preserve_history_and_sync_sources(self):
        stage = self.recheck_stage
        baseline_sha = stage["baseline_main_sha"]
        baseline_runtime = json.loads(git_bytes(baseline_sha, "localization/tw-edition/runtime.json"))
        baseline_register = json.loads(git_bytes(baseline_sha, REGISTER))
        baseline_items = {row["id"]: row for row in baseline_runtime["items"]}
        current_items = {row["id"]: row for row in self.runtime["items"]}
        source_rows = {row["id"]: row for row in self.runtime["sources"]}
        stage_items = {row["id"]: row for row in stage["items"]}
        new_ids = {"TW-20-008", "TW-20-009"}

        self.assertEqual(set(stage_items), new_ids)
        self.assertEqual(stage["reviewed_at"], "2026-12-06")
        self.assertEqual(stage["review_due_at"], "2027-03-06")
        self.assertFalse(stage["publication_ready"])
        self.assertEqual(stage["counts_before"]["substantive_rechecks"], len(baseline_register["substantive_rechecks"]))
        self.assertEqual(stage["counts_after"]["substantive_rechecks"], stage["counts_before"]["substantive_rechecks"] + len(new_ids))
        self.assertEqual(
            self.register["substantive_rechecks"][:len(baseline_register["substantive_rechecks"])],
            baseline_register["substantive_rechecks"],
        )
        self.assertEqual({row[0] for row in self.recheck_bundle["sources"]}, set(stage["new_source_ids"]))
        self.assertIn("nfa_ambulance_guide_2018", stage["source_records_reused"])
        self.assertNotIn("tw20_nfa_ambulance_2018", stage["new_source_ids"])

        for item_id in sorted(new_ids):
            with self.subTest(id=item_id):
                item = current_items[item_id]
                evidence = stage_items[item_id]
                review = self.reviews[item_id]
                history = [
                    row for row in self.register["substantive_rechecks"]
                    if row["id"] == item_id and row["reviewed_at"] == "2026-12-06"
                ]
                self.assertEqual(len(history), 1)
                record = history[0]
                body_bytes = (ROOT / item["target_path"]).read_bytes()
                body = body_bytes.decode("utf-8")
                digest = hashlib.sha256(body_bytes).hexdigest()
                baseline_body = baseline_items[item_id]["body"]
                self.assertEqual(hashlib.sha256(baseline_body.encode("utf-8")).hexdigest(), evidence["before_sha256"])
                self.assertEqual((item["body"], evidence["body"], record["body"]), (body, body, body))
                self.assertEqual((digest, evidence["after_sha256"], record["after_sha256"]), (digest, digest, digest))
                self.assertEqual((item["source_ids"], evidence["source_ids"], record["source_ids"], review["source_ids"]),
                                 (item["source_ids"], item["source_ids"], item["source_ids"], item["source_ids"]))
                self.assertEqual(self.manifest[item_id]["sources"], item["source_ids"])
                self.assertEqual((review["target_sha256"], review["source_reviewed_sha256"], review["after_sha256"]),
                                 (digest, digest, digest))
                review_digest = sha((ROOT / f"localization/reviews/{item_id}.json").read_bytes())
                self.assertEqual((evidence["review_sha256"], record["review_sha256"]), (review_digest, review_digest))
                self.assertEqual(review["source_bundle_path"], RECHECK_BUNDLE)
                self.assertEqual(review["source_bundle_sha256"], hashlib.sha256((ROOT / RECHECK_BUNDLE).read_bytes()).hexdigest())
                self.assertEqual(record["source_checks"], review["source_checks"])
                self.assertEqual({check["source_id"] for check in review["source_checks"]}, set(item["source_ids"]))
                self.assertEqual(
                    {url for url in re.findall(r"\]\((https://[^)]+)\)", body)},
                    {source_rows[source_id]["url"] for source_id in item["source_ids"]},
                )
                self.assertEqual(record["status"], "ai_source_rechecked_professional_pending")
                self.assertTrue(review["professional_review"]["required"])
                self.assertFalse(review["professional_review"]["obtained"])
                audit.validate_recheck_history(ROOT, record, item)

        fever = current_items["TW-20-008"]["body"]
        self.assertIn("中心體溫達38°C", fever)
        self.assertIn("耳溫與中心體溫相關性較差", fever)
        self.assertIn("不要等候回覆才出發", fever)
        self.assertNotIn("腋溫高於37.2°C", fever)
        head_injury = current_items["TW-20-009"]["body"]
        self.assertIn("國定假日除外", head_injury)
        self.assertIn("撥110", head_injury)
        self.assertIn("24小時113專線", head_injury)
        self.assertIn("約10至15分鐘", head_injury)
        self.assertIn("nfa_ambulance_guide_2018", self.reviews["TW-20-009"]["source_ids"])
        study = self.reviews["TW-20-009"]["statistics_assessed"][0]
        self.assertEqual(study["value"], {"窄定義": 18.7, "廣定義": 20.0})
        self.assertEqual(study["numerator"], {"窄定義病例": 356, "廣定義病例": 381})
        self.assertIsNone(study["denominator"])


if __name__ == "__main__":
    unittest.main()
