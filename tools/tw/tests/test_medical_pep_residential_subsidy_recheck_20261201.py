"""2026-12-01 PEP與住宿長照補助再審的歷史、來源及讀者內容契約。"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from review_contract import ROOT, validate_runtime
from ci_language_policy import audit_drafts
from retroactive_audit import _reader_fields_sha256, validate_reader_copy_cleanup_history, validate_recheck_history


BASE = "4bcdb45e9b688caab256bc8d4c8849c68fbd0789"
BATCH_PATH = "localization/medical-pep-residential-subsidy-recheck-20261201.json"
IDS = ("TW-13-038", "TW-17-011")


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    import subprocess

    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


class MedicalPepResidentialSubsidyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = read_json(BATCH_PATH)
        cls.runtime = validate_runtime()
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = {entry["id"]: entry for entry in read_json("localization/manifest.json")["entries"]}
        cls.register = read_json("localization/retroactive-review-register-20261019.json")
        cls.coverage = read_json("localization/tw-edition/coverage.json")

    def test_rechecks_are_append_only_and_hash_linked_to_baseline(self):
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual({row["id"] for row in self.batch["items"]}, set(IDS))

        baseline_register = json.loads(git_bytes(
            BASE, "localization/retroactive-review-register-20261019.json"
        ))
        history = self.register["substantive_rechecks"]
        prior_history = baseline_register["substantive_rechecks"]
        self.assertEqual(history[:len(prior_history)], prior_history)
        prior_copy_edits = baseline_register["reader_copy_cleanups"]
        copy_edits = self.register["reader_copy_cleanups"]
        self.assertEqual(copy_edits[:len(prior_copy_edits)], prior_copy_edits)
        appended_copy_edits = copy_edits[len(prior_copy_edits):]
        current_body_sha = {
            item_id: hashlib.sha256(item["body"].encode("utf-8")).hexdigest()
            for item_id, item in self.items.items()
        }
        current_reader_sha = {
            item_id: _reader_fields_sha256(item)
            for item_id, item in self.items.items()
        }
        for index, copy_edit in enumerate(appended_copy_edits, start=len(prior_copy_edits)):
            with self.subTest(copy_edit=copy_edit["id"]):
                item_id = copy_edit["id"]
                if (
                    copy_edit["after_sha256"] == current_body_sha[item_id]
                    and copy_edit.get("after_reader_sha256") == current_reader_sha[item_id]
                ):
                    # Validate the active cleanup against the current review file.
                    validate_reader_copy_cleanup_history(ROOT, copy_edit, self.items[item_id])
                    continue

                # A later copy edit or substantive recheck may supersede the
                # active review metadata while preserving this append-only body
                # edge. Verify that the next recorded edge starts at its exact
                # output hash instead of comparing this historical review with
                # today's review file.
                later_copy_edges = [
                    row for row in copy_edits[index + 1:]
                    if row["id"] == item_id
                    and row.get("before_sha256") == copy_edit["after_sha256"]
                    and row.get("before_reader_sha256") == copy_edit.get("after_reader_sha256")
                ]
                later_review_edges = [
                    row for row in history
                    if row["id"] == item_id
                    and row.get("before_sha256") == copy_edit["after_sha256"]
                ]
                self.assertTrue(
                    later_copy_edges or later_review_edges,
                    f"{item_id} 的歷史文字校正沒有接到後續正文版本",
                )

        current_rows = {
            row["id"]: row for row in history
            if row.get("reviewed_at") == "2026-12-01" and row.get("id") in IDS
        }
        batch_items = {row["id"]: row for row in self.batch["items"]}
        self.assertEqual(set(current_rows), set(IDS))

        baseline_runtime = json.loads(git_bytes(BASE, "localization/tw-edition/runtime.json"))
        baseline_items = {item["id"]: item for item in baseline_runtime["items"]}
        for item_id in IDS:
            with self.subTest(item_id=item_id):
                record = current_rows[item_id]
                batch_item = batch_items[item_id]
                self.assertEqual(record, batch_item)
                self.assertEqual(git_history.rewritten_revision(record["prior_revision"]), BASE)
                self.assertEqual(record["status"], "ai_source_rechecked_professional_pending")
                self.assertEqual(record["before_sha256"], hashlib.sha256(
                    baseline_items[item_id]["body"].encode("utf-8")
                ).hexdigest())

                item = self.items[item_id]
                review = read_json(f"localization/reviews/{item_id}.json")
                body = (ROOT / item["target_path"]).read_bytes()
                body_sha = hashlib.sha256(body).hexdigest()
                review_raw = (ROOT / f"localization/reviews/{item_id}.json").read_bytes()
                item_history = [row for row in history if row["id"] == item_id]
                self.assertTrue(item_history)
                latest_record = item_history[-1]
                if latest_record != record:
                    # Each appended review must connect to its actual Git baseline.
                    # There may be several edges after this historical batch.
                    start = item_history.index(record)
                    for previous, following in zip(item_history[start:], item_history[start + 1:]):
                        self.assertEqual(following["before_sha256"], previous["after_sha256"])
                    validate_recheck_history(ROOT, latest_record, item)
                self.assertEqual(body.decode("utf-8"), item["body"])
                self.assertEqual(body_sha, latest_record["after_sha256"])
                self.assertEqual(body_sha, review["target_sha256"])
                self.assertEqual(hashlib.sha256(review_raw).hexdigest(), latest_record["review_sha256"])
                self.assertEqual(review["source_checks"], latest_record["source_checks"])
                self.assertEqual(self.manifest[item_id]["sources"], item["source_ids"])
                self.assertEqual(review["review_due_at"], latest_record["review_due_at"])

    def test_source_bundle_contains_only_new_registry_rows_and_counts_match(self):
        bundle_path = self.batch["source_bundle_path"]
        bundle_raw = (ROOT / bundle_path).read_bytes()
        bundle = json.loads(bundle_raw)
        bundle_sha = hashlib.sha256(bundle_raw).hexdigest()
        self.assertEqual(bundle_sha, self.batch["source_bundle_sha256"])
        self.assertEqual(bundle_sha, self.batch["items"][0]["source_bundle_sha256"])
        self.assertEqual({row[0] for row in bundle["sources"]}, set(self.batch["new_source_ids"]))
        for row in bundle["sources"]:
            source = self.sources[row[0]]
            self.assertEqual(row, [source["id"], source["title"], source["url"], source["supports"]])

        for item_id in IDS:
            review = read_json(f"localization/reviews/{item_id}.json")
            item_history = [row for row in self.register["substantive_rechecks"] if row["id"] == item_id]
            self.assertTrue(item_history)
            latest_record = item_history[-1]
            self.assertEqual(latest_record["source_bundle_sha256"], review["source_bundle_sha256"])
            self.assertEqual(latest_record["source_bundle_path"], review["source_bundle_path"])
            current_bundle_raw = (ROOT / review["source_bundle_path"]).read_bytes()
            self.assertEqual(hashlib.sha256(current_bundle_raw).hexdigest(), review["source_bundle_sha256"])
            historical_record = next(row for row in self.batch["items"] if row["id"] == item_id)
            self.assertEqual(historical_record["source_bundle_sha256"], bundle_sha)
            self.assertEqual(historical_record["source_bundle_path"], bundle_path)

        self.assertEqual(audit_drafts(), self.coverage)
        after = self.batch["counts_after"]
        current = {
            "core_reviewed_entries": self.coverage["core_reviewed_entries"],
            "runtime_items": len(self.runtime["items"]),
            "runtime_sources": len(self.runtime["sources"]),
            "source_registry": self.coverage["registry_sources"],
            "json_files_checked": self.coverage["json_files_checked"],
            "coverage_json_files": self.coverage["json_files_checked"],
            "substantive_rechecks": len(self.register["substantive_rechecks"]),
            "core_completed": self.coverage["publication_completed_entries"],
        }
        for key, value in current.items():
            self.assertGreaterEqual(value, after[key], key)
        self.assertEqual(after["core_total"], self.coverage["publication_total_entries"])
        self.assertFalse(after["publication_ready"])
        self.assertFalse(self.coverage["publication_ready"])

    def test_reader_copy_keeps_urgent_and_time_limited_actions_without_internal_notes(self):
        pep = self.items["TW-13-038"]["body"]
        for phrase in (
            "72小時內開始", "24小時內最佳", "工作單位應於暴露事件後1週內",
            "最遲須在暴露日起6個月內送件", "每次暴露分母",
        ):
            self.assertIn(phrase, pep)
        self.assertNotIn("870", pep)
        self.assertNotIn("941", pep)
        self.assertNotIn("AI輔助", pep)
        self.assertNotIn("暴露者須於24小時內報告", pep)

        long_term_care = self.items["TW-17-011"]["body"]
        for phrase in (
            "每月補助新臺幣1萬5,000元", "全年最高18萬元", "每月最高5,000元",
            "全年最高6萬元", "2026年9月30日前已實際入住者", "第二階段申請期限為2026年12月16日",
            "申請書填寫日期認定", "申請人的申請意思",
        ):
            self.assertIn(phrase, long_term_care)
        self.assertNotIn("AI來源再審", long_term_care)
        self.assertNotIn("專業審閱仍待", long_term_care)


if __name__ == "__main__":
    unittest.main()
