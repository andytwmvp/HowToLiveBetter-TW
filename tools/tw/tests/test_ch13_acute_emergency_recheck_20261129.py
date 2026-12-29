"""第13章五篇急症實質再審：內容、來源、分母及歷史契約。"""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
import retroactive_audit as audit
from reader_copy_test_support import assert_body_version_matches_review_or_cleanup
from review_contract import ROOT, validate_runtime
from retroactive_audit import validate_recheck_history, assert_preserved_or_rechecked

BASE = "4dd74111dd1c50950556abd39058eda26b22ada9"
DATE = "2026-11-29"
ITEM_DATES = {"TW-13-021": "2026-11-30"}
DUE = "2027-02-28"
BATCH_PATH = "localization/ch13-acute-emergency-review-recheck-20261129.json"
SOURCE_PATH = "localization/tw-edition/sources/ch13-acute-emergency-review-recheck-20261129.json"
IDS = ("TW-13-004", "TW-13-009", "TW-13-021", "TW-13-008", "TW-13-011")
NEW_SOURCES = {
    "ch13_nfa_ems_guide_2018",
    "ch13_headache_society_sudden_2022",
    "ch13_miaoli_fire_intracranial_202607",
    "ch13_aha_first_aid_chemical_eye_2024",
    "ch13_chemical_nfa_eye_scope_20261130",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_json(revision, path):
    raw = subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)
    return json.loads(raw)


class Chapter13AcuteEmergencyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = {item["id"]: item for item in read_json("localization/manifest.json")["entries"]}
        cls.reviews = {key: read_json(f"localization/reviews/{key}.json") for key in IDS}
        cls.register = read_json("localization/retroactive-review-register-20261019.json")
        cls.batch = read_json(BATCH_PATH)
        cls.batch_items = {item["id"]: item for item in cls.batch["items"]}
        cls.baseline_runtime = git_json(BASE, "localization/tw-edition/runtime.json")
        cls.baseline_items = {item["id"]: item for item in cls.baseline_runtime["items"]}
        cls.baseline_register = git_json(BASE, "localization/retroactive-review-register-20261019.json")
        cls.baseline_reviews = {key: git_json(BASE, f"localization/reviews/{key}.json") for key in IDS}
        cls.live_items = cls.items.copy()
        cls.items = cls.items.copy()
        cls.reviews = cls.reviews.copy()
        cls.manifest = cls.manifest.copy()
        for key in IDS:
            later = next((r for r in cls.register["substantive_rechecks"]
                          if r["id"] == key and r["reviewed_at"] > ITEM_DATES.get(key, DATE)), None)
            if later is None:
                continue
            revision = later["prior_revision"]
            cls.items[key] = next(i for i in git_json(revision, "localization/tw-edition/runtime.json")["items"] if i["id"] == key)
            cls.reviews[key] = git_json(revision, f"localization/reviews/{key}.json")
            cls.manifest[key] = next(i for i in git_json(revision, "localization/manifest.json")["entries"] if i["id"] == key)


    def test_batch_and_append_only_history_match_runtime_manifest_and_hashes(self):
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(self.batch["reviewed_at"], DATE)
        self.assertEqual(self.batch["finalized_at"], "2026-11-30")
        self.assertEqual(self.batch["review_due_at"], DUE)
        self.assertEqual(tuple(self.batch["risk_order"]), IDS)
        self.assertEqual(set(self.batch_items), set(IDS))
        self.assertEqual(set(self.batch["new_source_ids"]), NEW_SOURCES)
        self.assertTrue(self.batch["professional_review"]["required"])
        self.assertFalse(self.batch["professional_review"]["obtained"])
        self.assertFalse(self.batch["publication_ready"])

        base_rows = self.baseline_register["substantive_rechecks"]
        rows = self.register["substantive_rechecks"]
        self.assertEqual(rows[:len(base_rows)], base_rows)
        # Later stages append new rechecks to this register. Verify this batch
        # is present without freezing the lifetime register length.
        self.assertGreaterEqual(len(rows) - len(base_rows), len(IDS))

        for item_id in IDS:
            with self.subTest(item_id=item_id):
                item = self.items[item_id]
                record = self.batch_items[item_id]
                review = self.reviews[item_id]
                reviewed_at = ITEM_DATES.get(item_id, DATE)
                path = ROOT / item["target_path"]
                later = next((r for r in self.register["substantive_rechecks"]
                              if r["id"] == item_id and r["reviewed_at"] > reviewed_at), None)
                body_bytes = (subprocess.check_output(
                    ["git", "show", git_history.rewritten_git_object_spec(later["prior_revision"] + ":" + item["target_path"])], cwd=ROOT
                ) if later else path.read_bytes())
                body = body_bytes.decode("utf-8")
                digest = hashlib.sha256(body_bytes).hexdigest()
                history = [row for row in rows if row["id"] == item_id and row["reviewed_at"] == reviewed_at]
                self.assertEqual(len(history), 1)
                row = history[0]
                self.assertEqual(record["reviewed_at"], reviewed_at)
                self.assertEqual(git_history.rewritten_revision(row["prior_revision"]), BASE)
                self.assertEqual(row["status"], "ai_source_rechecked_professional_pending")
                self.assertEqual(row["after_sha256"], record["after_sha256"])
                self.assertEqual(record["before_sha256"], row["before_sha256"])
                self.assertEqual(item["body"], body)
                self.assertEqual(item["reviewed_at"], reviewed_at)
                self.assertEqual(item["review_due_at"], DUE)
                self.assertEqual(item["review_status"], "source_checked")
                self.assertEqual(review["target_sha256"], digest)
                self.assertEqual(review["source_reviewed_sha256"], record["after_sha256"])
                if digest != record["after_sha256"]:
                    edges = [edge for edge in audit._historical_reader_copy_edges(ROOT, item_id)
                             if edge[2]["after_sha256"] == digest
                             and edge[2]["before_sha256"] == record["after_sha256"]]
                    self.assertEqual(len(edges), 1)
                self.assertEqual(hashlib.sha256(item["body"].encode()).hexdigest(), digest)
                cleanup = review.get("reader_copy_cleanup")
                if digest != record["after_sha256"]:
                    self.assertIsInstance(cleanup, dict)
                    self.assertEqual(cleanup["after_sha256"], digest)
                self.assertEqual(review["source_checks"], row["source_checks"])
                self.assertEqual(review["review_due_at"], DUE)
                self.assertEqual(self.manifest[item_id]["sources"], item["source_ids"])
                self.assertEqual(self.manifest[item_id]["verified_at"], reviewed_at)
                self.assertEqual(row["source_ids"], item["source_ids"])
                self.assertEqual(row["previous_body"], self.baseline_items[item_id]["body"])
                refs = set(re.findall(r"\]\((https?://[^)]+)\)", body))
                expected = {self.sources[source_id]["url"] for source_id in item["source_ids"]}
                review_urls = {check["url"] for check in review["source_checks"]}
                self.assertEqual(refs, expected)
                self.assertEqual(review_urls, expected)
                self.assertTrue(row["statistics_assessed"])
                for statistic in row["statistics_assessed"]:
                    for field in ("period", "scope", "population", "numerator", "denominator", "event_definition", "data_type", "limitations"):
                        self.assertIn(field, statistic)
                self.assertEqual(row["limits"], review["limits"])
                assert_preserved_or_rechecked(self, item, self.live_items[item_id])
                latest = next(r for r in reversed(self.register["substantive_rechecks"]) if r["id"] == item_id)
                validate_recheck_history(ROOT, latest, self.live_items[item_id])

    def test_source_bundle_and_frequency_limits_are_explicit(self):
        bundle = read_json(SOURCE_PATH)
        self.assertEqual(self.batch["source_bundle_path"], SOURCE_PATH)
        self.assertEqual(
            self.batch["source_bundle_sha256"],
            hashlib.sha256((ROOT / SOURCE_PATH).read_bytes()).hexdigest(),
        )
        self.assertEqual({row[0] for row in bundle["sources"]}, NEW_SOURCES)

        stroke = self.items["TW-13-004"]["body"]
        self.assertIn("後循環中風", stroke)
        self.assertIn("FAST主要觀察臉、手和說話", stroke)
        frequency = self.batch_items["TW-13-004"]["frequency_assessment"]
        self.assertIn("24,266", frequency)
        self.assertIn("589", frequency)
        self.assertIn("單院", frequency)

        leg = self.items["TW-13-011"]["body"]
        self.assertIn("儘快安排醫療評估", leg)
        self.assertNotIn("最好當天接受評估", leg)

        chemical = self.items["TW-13-021"]["body"]
        self.assertIn("先立即以大量流動清水沖眼", chemical)
        self.assertIn("先刷除乾粉再沖水", chemical)
        self.assertIn("是皮膚處置，不能直接套用到眼睛", chemical)
        self.assertIn("消防署救護教科書對部分粉末／金屬化學品列出禁水警語", chemical)
        self.assertIn("避免沖到另一眼", chemical)
        self.assertIn("生石灰", chemical)
        self.assertIn("不能推論", chemical)
        self.assertTrue(self.reviews["TW-13-021"]["reader_copy_cleanup"])

    def test_chemical_eye_source_scope_correction_preserves_history(self):
        old_id = "ch13_chemical_nfa_20261104"
        new_id = "ch13_chemical_nfa_eye_scope_20261130"
        old_source = next(
            source for source in self.baseline_runtime["sources"]
            if source["id"] == old_id
        )
        new_source = self.sources[new_id]
        item = self.items["TW-13-021"]
        review = self.reviews["TW-13-021"]
        row = next(
            entry for entry in self.register["substantive_rechecks"]
            if entry["id"] == "TW-13-021" and entry["reviewed_at"] == "2026-11-30"
        )
        record = self.batch_items["TW-13-021"]
        bundle = read_json(SOURCE_PATH)
        retired = {
            "id": old_id,
            "disposition": "replaced",
            "replacement_ids": [new_id],
            "reason": "舊來源 supports 將消防署教材的禁水例外限於列出的特定反應性物質，超出原頁明示；新來源改為精確記錄同段沖洗指示與禁水警語未分別界定皮膚／眼睛範圍，舊來源物件保留供歷史追溯。",
            "prior_source_sha256": hashlib.sha256(
                json.dumps(old_source, ensure_ascii=False, sort_keys=True).encode("utf-8")
            ).hexdigest(),
            "preserved_in_runtime": True,
        }

        self.assertEqual(self.sources[old_id], old_source)
        self.assertNotIn(old_id, item["source_ids"])
        self.assertIn(new_id, item["source_ids"])
        self.assertIn(new_id, self.manifest["TW-13-021"]["sources"])
        self.assertEqual(new_source["accessed_at"], "2026-11-30")
        self.assertIn("未分別說明警語適用於皮膚或眼睛", new_source["supports"])
        self.assertNotIn("只將禁水例外限於", new_source["supports"])

        source_check = next(check for check in review["source_checks"] if check["source_id"] == new_id)
        self.assertEqual(source_check, next(check for check in row["source_checks"] if check["source_id"] == new_id))
        self.assertEqual(source_check, next(check for check in record["source_checks"] if check["source_id"] == new_id))
        self.assertEqual(review["source_checks"], row["source_checks"])
        self.assertEqual(record["retired_sources"], [retired])
        self.assertEqual(row["retired_sources"], [retired])
        self.assertEqual(bundle["sources"][-1], [new_id, new_source["title"], new_source["url"], new_source["supports"]])

        coverage = read_json("localization/tw-edition/coverage.json")
        self.assertGreaterEqual(coverage["registry_sources"], self.batch["counts_after"]["source_registry"])
        self.assertGreaterEqual(coverage["json_files_checked"], self.batch["counts_after"]["json_files_checked"])
        self.assertFalse(coverage["publication_ready"])


if __name__ == "__main__":
    unittest.main()
