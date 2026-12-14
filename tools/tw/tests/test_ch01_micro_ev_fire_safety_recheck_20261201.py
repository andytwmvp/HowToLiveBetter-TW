"""第1章微型電動二輪車充電安全的實質再審契約。"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from review_contract import ROOT, publication_report, validate_runtime


ITEM_ID = "TW-01-006"
NEW_SOURCE_ID = "ch01_nfa_micro_ev_fire_safety_20261201"
BATCH_PATH = "localization/ch01-micro-ev-fire-safety-recheck-20261201.json"
BUNDLE_PATH = "localization/tw-edition/sources/ch01-micro-ev-fire-safety-recheck-20261201.json"


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def sha256(value):
    return hashlib.sha256(value).hexdigest()


class Chapter01MicroEvFireSafetyRecheckTests(unittest.TestCase):
    def test_body_preserves_scoped_safety_advice_and_statistical_limits(self):
        runtime = validate_runtime()
        item = next(value for value in runtime["items"] if value["id"] == ITEM_ID)
        body = item["body"]
        self.assertIn("微型電動二輪車", body)
        self.assertIn("空曠處充電", body)
        self.assertIn("住宅用火警警報器", body)
        self.assertIn("住警器不代表該處因此可以充電", body)
        self.assertIn("71件", body)
        self.assertIn("29.3%", body)
        self.assertIn("未提供各車種保有量、行駛里程或充電使用時數等暴露分母", body)
        self.assertIn("不能換算個人機率", body)
        self.assertNotIn("將新北與臺北不同分類", body)
        self.assertNotIn("應急管理部", body)
        self.assertNotIn("人民幣", body)

    def test_source_review_and_append_only_history_are_aligned(self):
        manifest = {entry["id"]: entry for entry in load("localization/manifest.json")["entries"]}
        runtime = validate_runtime()
        items = {item["id"]: item for item in runtime["items"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        review = load("localization/reviews/" + ITEM_ID + ".json")
        batch = load(BATCH_PATH)
        evidence = batch["items"][0]
        bundle = load(BUNDLE_PATH)
        item = items[ITEM_ID]
        raw = (ROOT / manifest[ITEM_ID]["target_path"]).read_bytes()

        self.assertEqual(manifest[ITEM_ID]["sources"], item["source_ids"])
        self.assertEqual(raw.decode("utf-8"), item["body"])
        self.assertEqual(sha256(raw), review["target_sha256"])
        self.assertEqual(review["source_reviewed_sha256"], evidence["after_sha256"])
        self.assertEqual(review["reviewed_at"], evidence["reviewed_at"])
        self.assertEqual(review["review_due_at"], evidence["review_due_at"])
        self.assertEqual(evidence["status"], "ai_source_rechecked_professional_pending")
        self.assertEqual(evidence["source_ids"], item["source_ids"])
        self.assertEqual(evidence["source_checks"], review["source_checks"])
        self.assertEqual({source["url"] for source in review["source_checks"]},
                         {sources[source_id]["url"] for source_id in item["source_ids"]})
        self.assertIn(NEW_SOURCE_ID, item["source_ids"])
        self.assertIn("空曠處充電", sources[NEW_SOURCE_ID]["supports"])
        self.assertIn("住宅用火警警報器", sources[NEW_SOURCE_ID]["supports"])
        self.assertEqual(bundle["sources"][0][0], NEW_SOURCE_ID)

        prior_runtime = json.loads(subprocess.check_output(
            ["git", "show", git_history.rewritten_git_object_spec(batch["baseline_main_sha"] + ":localization/tw-edition/runtime.json")],
            cwd=ROOT, text=True,
        ))
        prior_sources = {source["id"]: source for source in prior_runtime["sources"]}
        retired = evidence["retired_sources"][0]
        old_source = prior_sources[retired["id"]]
        self.assertEqual(sources[retired["id"]], old_source)
        self.assertEqual(retired["prior_source_sha256"], sha256(
            json.dumps(old_source, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ))

    def test_progress_counts_add_evidence_without_promoting_publication(self):
        batch = load(BATCH_PATH)
        before, after = batch["counts_before"], batch["counts_after"]
        self.assertEqual(after["core_completed"], before["core_completed"])
        self.assertEqual(after["runtime_items"], before["runtime_items"])
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + 1)
        self.assertEqual(after["source_registry"], before["source_registry"] + 1)
        self.assertEqual(after["json_files_checked"], before["json_files_checked"] + 2)
        self.assertEqual(after["substantive_rechecks"], before["substantive_rechecks"] + 1)
        self.assertEqual(after["unresolved_source_id_kinds"], before["unresolved_source_id_kinds"])
        self.assertEqual(after["unresolved_reference_occurrences"], before["unresolved_reference_occurrences"])
        self.assertEqual(after["publication_ready"], before["publication_ready"])
        self.assertFalse(publication_report()["publication_ready"])
        current_completed = publication_report()["publication_completed_entries"]
        current_core = sum(
            1 for entry in load("localization/manifest.json")["entries"]
            if entry["status"] == "verified"
            and entry["id"].startswith("TW-")
            and not entry["id"].startswith("TW-NAV-")
        )
        # The batch snapshot is historical; later valid publications advance
        # the live total without changing this batch's before/after evidence.
        self.assertGreaterEqual(current_completed, after["core_completed"])
        self.assertEqual(current_completed, current_core)


if __name__ == "__main__":
    unittest.main()
