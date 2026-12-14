"""第二章健康草稿來源再審歷史及後續正式發布狀態契約。"""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
import retroactive_audit as audit

ROOT = audit.ROOT
BASE = "03654f074a1a2bca6165d95ecbece71b323c6dab"
DRAFT_RECHECK_SNAPSHOT = "7c2e1e73cc8e2eea2a70c80b1fac77137e97c790"
# This commit captured the first published recheck from the reviewed drafts,
# before later reviews added TW-02-021 to the same historical register.
PUBLISHED_RECHECK_SNAPSHOT = "1ecf730dc3d4c375a56d24fe058befa1e5a2de7d"
IDS = {"TW-02-006", "TW-02-008", "TW-02-021", "TW-02-045"}
PUBLISHED_FROM_REVIEWED_DRAFT = {"TW-02-006", "TW-02-008", "TW-02-021", "TW-02-045"}
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"


def read(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


class ChapterTwoHealthDraftRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = read("localization/manifest.json")
        cls.runtime = read("localization/tw-edition/runtime.json")
        cls.register = read(REGISTER_PATH)
        cls.register_at_snapshot = json.loads(
            subprocess.check_output(
                ["git", "show", f"{PUBLISHED_RECHECK_SNAPSHOT}:{REGISTER_PATH}"],
                cwd=ROOT,
                text=True,
            )
        )
        cls.chapter = read("localization/tw-edition/chapters/02.json")

    def test_a_formally_published_item_keeps_its_historical_draft_review(self):
        entries = {entry["id"]: entry for entry in self.manifest["entries"]}
        runtime_ids = {item["id"] for item in self.runtime["items"]}
        for key in PUBLISHED_FROM_REVIEWED_DRAFT:
            with self.subTest(id=key):
                self.assertEqual(entries[key]["status"], "verified")
                self.assertIsInstance(entries[key]["target_path"], str)
                self.assertIn(key, runtime_ids)

    def test_draft_rechecks_are_append_only_and_separate_from_published_rechecks(self):
        rows = self.register.get("draft_substantive_rechecks")
        self.assertIsInstance(rows, list)
        self.assertTrue(IDS.issubset({row["id"] for row in rows}))
        self.assertTrue(all(row["status"] == "ai_source_rechecked_draft_unpublished" for row in rows))
        self.assertTrue(all(git_history.rewritten_revision(row["prior_revision"]) == BASE for row in rows))

    def test_drafts_use_taiwan_current_law_and_frequency_limits(self):
        rows = {f"TW-02-{row[0]:03}": row for row in self.chapter["entries"]}
        self.assertIn("在學國中及高中職過去30天使用率分別為2.1%與5.1%", rows["TW-02-006"][2])
        self.assertIn("現行法第15條未列單純持有為獨立禁止行為", rows["TW-02-006"][4])
        self.assertIn("8,522", rows["TW-02-008"][2])
        self.assertIn("不等於嚼檳榔造成的個人機率", rows["TW-02-008"][4])
        self.assertIn("0800-255959", rows["TW-02-021"][3])
        self.assertIn("停止飲酒前先找醫療人員", rows["TW-02-021"][4])
        self.assertIn("約25%", rows["TW-02-045"][2])
        self.assertIn("2017-2020", rows["TW-02-045"][2])
        self.assertIn("不是每年新發病例或個人發病機率", rows["TW-02-045"][4])

    def test_oral_bleeding_warning_has_a_specific_official_source(self):
        row = next(row for row in self.chapter["entries"] if row[0] == 8)
        self.assertIn("出血", row[3])
        self.assertIn("oral_bleeding_warning", row[5].split())
        record = next(row for row in self.register["draft_substantive_rechecks"] if row["id"] == "TW-02-008")
        review = read(record["review_path"])
        check = next(source for source in review["source_checks"] if source["source_id"] == "oral_bleeding_warning")
        self.assertIn("出血", check["supporting_passage"])
        self.assertIn("hpa.gov.tw", check["url"])

    def test_each_draft_review_preserves_before_after_row_and_source_evidence(self):
        records = {row["id"]: row for row in self.register["draft_substantive_rechecks"]}
        rows = {f"TW-02-{row[0]:03}": row for row in self.chapter["entries"]}
        for key in IDS:
            with self.subTest(id=key):
                record = records[key]
                review = read(record["review_path"])
                self.assertEqual(review["id"], key)
                self.assertEqual(review["original_draft"], self._row_at(BASE, key))
                # This draft recheck is an immutable historical snapshot. The
                # item was later published and substantively re-reviewed, so
                # the current chapter row is expected to differ for TW-02-006.
                self.assertEqual(review["current_draft"], self._row_at(DRAFT_RECHECK_SNAPSHOT, key))
                self.assertEqual(record["before_sha256"], review["before_sha256"])
                self.assertEqual(record["after_sha256"], review["after_sha256"])
                for field in ("taiwan_context", "frequency_assessment", "changes", "unresolved_questions"):
                    self.assertEqual(record[field], review[field])
                self.assertTrue(record["taiwan_context"].strip())
                self.assertTrue(record["frequency_assessment"].strip())
                self.assertTrue(record["changes"].strip())
                self.assertTrue(record["unresolved_questions"])
                self.assertTrue(review["source_checks"])
                for source in review["source_checks"]:
                    self.assertTrue(source["claim"])
                    self.assertTrue(source["supporting_passage"])
                    self.assertEqual(source["accessed_at"], "2026-10-31")
                    self.assertTrue(source["retrieval_method"])

    def test_draft_rechecks_stay_separate_from_published_records(self):
        records = audit.validate_draft_recheck_records(ROOT, self.register, self.manifest, self.runtime)
        self.assertEqual(len(records), len(self.register["draft_substantive_rechecks"]))
        self.assertTrue(IDS.issubset({item["id"] for item in records}))
        draft_records = {item["id"]: item for item in records}
        historical_published_rechecks = [
            item
            for item in self.register_at_snapshot["substantive_rechecks"]
            if item["id"] in IDS
        ]
        published_rechecks = [
            item for item in self.register["substantive_rechecks"] if item["id"] in IDS
        ]
        self.assertEqual([item["id"] for item in historical_published_rechecks], ["TW-02-006"])
        self.assertEqual(
            published_rechecks[: len(historical_published_rechecks)],
            historical_published_rechecks,
            "later published rechecks must append without rewriting the historical snapshot",
        )
        self.assertTrue(all(item["status"] != "ai_source_rechecked_draft_unpublished" for item in published_rechecks))
        self.assertEqual(draft_records["TW-02-006"]["status"], "ai_source_rechecked_draft_unpublished")
        self.assertEqual(historical_published_rechecks[0]["reviewed_at"], "2026-11-18")
        self.assertNotEqual(
            draft_records["TW-02-006"]["review_path"],
            historical_published_rechecks[0]["review_path"],
        )
        self.assertTrue(PUBLISHED_FROM_REVIEWED_DRAFT.issubset({item["id"] for item in records}))
        self.assertFalse(audit.load(ROOT, "localization/tw-edition/coverage.json")["publication_ready"])

    def test_audit_rejects_a_draft_recheck_if_manifest_and_runtime_are_out_of_sync(self):
        validator = getattr(audit, "validate_draft_recheck_records", None)
        self.assertTrue(callable(validator))
        unpublished = copy.deepcopy(self.manifest)
        entry = next(entry for entry in unpublished["entries"] if entry["id"] == "TW-02-006")
        entry["status"] = "pending"
        entry["target_path"] = None
        entry["sources"] = []
        with self.assertRaises(ValueError):
            validator(ROOT, self.register, unpublished, self.runtime)

        runtime_without_publication = copy.deepcopy(self.runtime)
        runtime_without_publication["items"] = [
            item for item in runtime_without_publication["items"] if item["id"] != "TW-02-006"
        ]
        with self.assertRaises(ValueError):
            validator(ROOT, self.register, self.manifest, runtime_without_publication)

    def test_audit_rejects_a_review_with_a_different_prior_revision(self):
        record = next(row for row in self.register["draft_substantive_rechecks"] if row["id"] == "TW-02-008")
        original_load = audit.load

        def load_with_wrong_revision(root, relative):
            value = original_load(root, relative)
            if relative == record["review_path"]:
                value["prior_revision"] = "0" * 40
            return value

        with patch.object(audit, "load", side_effect=load_with_wrong_revision):
            with self.assertRaisesRegex(ValueError, "證據檔與登錄"):
                audit.validate_draft_recheck_records(ROOT, self.register, self.manifest, self.runtime)

    def test_audit_rejects_review_register_limitation_drift(self):
        record = next(row for row in self.register["draft_substantive_rechecks"] if row["id"] == "TW-02-008")
        original_load = audit.load

        def load_with_missing_limit(root, relative):
            value = original_load(root, relative)
            if relative == record["review_path"]:
                value["unresolved_questions"] = value["unresolved_questions"][:-1]
            return value

        with patch.object(audit, "load", side_effect=load_with_missing_limit):
            with self.assertRaisesRegex(ValueError, "證據檔與登錄"):
                audit.validate_draft_recheck_records(ROOT, self.register, self.manifest, self.runtime)

    @staticmethod
    def _row_at(revision, key):
        raw = subprocess.check_output(
            ["git", "show", git_history.rewritten_git_object_spec(f"{revision}:localization/tw-edition/chapters/02.json")],
            cwd=ROOT,
            text=True,
        )
        chapter = json.loads(raw)
        row = next(row for row in chapter["entries"] if f"TW-02-{row[0]:03}" == key)
        return row


if __name__ == "__main__":
    unittest.main()
