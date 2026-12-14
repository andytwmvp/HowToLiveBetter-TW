"""第13章偏遠地區迷途條目的逐題主題保真度與旅外範圍驗證。"""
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

from retroactive_audit import (
    _historical_recheck_edges,
    _reader_fields_sha256,
    validate_reader_copy_cleanup_history,
)


BASE = "488f8bdb7fb690590f708858ab533b8f9e5dd8ac"
# This historical contract describes the reader state after PR #215. Later
# substantive rechecks may change the live article without adding a copy-edit
# edge, so keep this batch test pinned to its actual post-cleanup snapshot.
COPY_BASE = "d84b331656cd4a22a7797bc94bafec42ebc99028"
ITEM_ID = "TW-13-027"
BODY_PATH = "locales/zh-TW/book/ch13/TW-13-027.md"
REVIEW_PATH = f"localization/reviews/{ITEM_ID}.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
BATCH_PATH = "localization/topic-fidelity-remote-travel-20261114.json"
SOURCE_PATH = "localization/tw-edition/sources/topic-fidelity-remote-travel-20261114.json"
SOURCE_ID = "ch13_deathvalley_nps_incident_20260821"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def read_at(revision, path):
    return json.loads(git_bytes(revision, path).decode("utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class RemoteTravelTopicFidelityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = read_at(COPY_BASE, "localization/tw-edition/runtime.json")
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = {
            item["id"]: item
            for item in read_at(COPY_BASE, "localization/manifest.json")["entries"]
        }
        cls.review = read_at(COPY_BASE, REVIEW_PATH)
        cls.register = read_at(COPY_BASE, REGISTER_PATH)
        cls.batch = read_at(COPY_BASE, BATCH_PATH)
        cls.item = cls.items[ITEM_ID]
        cls.entry = cls.manifest[ITEM_ID]
        cls.record = next(
            row for row in reversed(cls.register["substantive_rechecks"])
            if row["id"] == ITEM_ID and row["reviewed_at"] == "2026-11-14"
        )
        current_digest = sha(cls.item["body"].encode("utf-8"))
        copy_rows = [
            row for row in reversed(cls.register["reader_copy_cleanups"])
            if row.get("id") == ITEM_ID
            and row.get("transform") in {"reader_copy_cleanup_v5", "reader_copy_cleanup_v6"}
        ]
        current_reader_digest = _reader_fields_sha256(cls.item)
        cls.copy_cleanup = next(
            row for row in copy_rows
            if row.get("after_sha256") == current_digest
            and row.get("after_reader_sha256") == current_reader_digest
        )
        cls.prior_copy_cleanup = next(
            row for row in copy_rows
            if row.get("after_sha256") == cls.copy_cleanup.get("before_sha256")
            and row.get("after_reader_sha256") == cls.copy_cleanup.get("before_reader_sha256")
        )

    def test_recheck_is_append_only_hash_bound_and_source_complete(self):
        prior_body = git_bytes(BASE, BODY_PATH)
        prior_review = git_bytes(BASE, REVIEW_PATH)
        current_body = git_bytes(COPY_BASE, BODY_PATH)
        body_sha = sha(current_body)

        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(git_history.rewritten_revision(self.record["prior_revision"]), BASE)
        self.assertEqual(self.record["before_sha256"], sha(prior_body))
        self.assertEqual(self.record["previous_body"], prior_body.decode("utf-8"))
        self.assertEqual(self.record["prior_review_sha256"], sha(prior_review))
        # The 11/14 substantive review remains bound to the body it checked.
        # The later, exact reader-copy correction is a separate append-only edge.
        self.assertEqual(self.record["after_sha256"], self.prior_copy_cleanup["before_sha256"])
        self.assertEqual(self.prior_copy_cleanup["after_sha256"], self.copy_cleanup["before_sha256"])
        self.assertEqual(self.prior_copy_cleanup["after_reader_sha256"], self.copy_cleanup["before_reader_sha256"])
        self.assertEqual(self.review["source_reviewed_sha256"], self.copy_cleanup["before_sha256"])
        self.assertEqual(self.copy_cleanup["after_sha256"], body_sha)
        self.assertEqual(self.review["target_sha256"], body_sha)
        self.assertEqual(
            self.batch["items"][0]["review_sha256"],
            self.prior_copy_cleanup["prior_review_sha256"],
        )
        previous_cleanup_review = git_bytes(
            self.copy_cleanup["prior_revision"], REVIEW_PATH
        )
        self.assertEqual(
            sha(previous_cleanup_review),
            self.copy_cleanup["prior_review_sha256"],
        )
        self.assertEqual(self.entry["verified_at"], self.review["reviewed_at"])
        self.assertEqual(self.entry["sources"], self.item["source_ids"])
        self.assertEqual(self.review["source_ids"], self.item["source_ids"])
        self.assertEqual(self.record["source_checks"], self.review["source_checks"])
        self.assertEqual(self.record["statistics_assessed"], self.review["statistics_assessed"])
        self.assertFalse(self.review["professional_review"]["obtained"])
        self.assertEqual(self.review["review_due_at"], "2027-02-14")
        validate_reader_copy_cleanup_history(
            ROOT, self.copy_cleanup, self.item, snapshot_revision=COPY_BASE
        )
        historical_rechecks = [
            edge for edge in _historical_recheck_edges(ROOT, ITEM_ID)
            if edge[2] == self.record
        ]
        self.assertEqual(len(historical_rechecks), 1)
        self.assertEqual(
            sha(historical_rechecks[0][1]["body"].encode("utf-8")),
            self.record["after_sha256"],
        )

        body = current_body.decode("utf-8")
        body_urls = set(re.findall(r"\]\((https://[^)]+)\)", body))
        runtime_urls = {self.sources[source_id]["url"] for source_id in self.item["source_ids"]}
        checked_urls = {check["url"] for check in self.review["source_checks"]}
        self.assertEqual(body_urls, runtime_urls)
        self.assertEqual(checked_urls, runtime_urls)
        self.assertIn(SOURCE_ID, self.batch["new_source_ids"])
        self.assertEqual(read(SOURCE_PATH)["sources"][0][0], SOURCE_ID)

    def test_taiwan_first_guidance_and_bounded_travel_context(self):
        body = self.item["body"]
        self.assertLess(body.index("撥119"), body.index("旅外沙漠或偏遠道路的提醒"))
        for phrase in (
            "只適用於行程確實會到沙漠或偏遠道路的人",
            "美國死亡谷國家公園管理局2026年8月通報",
            "這是死亡谷的個案及當地建議",
            "目前沒有可估算臺灣旅客在沙漠或偏遠道路受困機率的可比統計",
            "依現場狀況與指示行動",
            "不是CSFB型號",
        ):
            self.assertIn(phrase, body)
        overseas_section = body.split("## 旅外沙漠或偏遠道路的提醒", 1)[1]
        self.assertNotIn("撥119", overseas_section)
        self.assertNotIn("每人每天4公升", body)
        self.assertNotIn("三聲短", body)
        self.assertIn("旅外聯絡方式另見第21章", body)

    def test_topic_decision_distinguishes_relevance_from_bulk_restoration(self):
        topic = self.review["topic_fidelity_review"]
        self.assertEqual(topic["decision"], "retain_bounded_overseas_travel_safety_content")
        self.assertIn("不整篇恢復外地沙漠程序", topic["reader_content_decision"])
        self.assertIn("臺灣日常山域需求", topic["reason"])
        self.assertIsNone(self.review["statistics_assessed"][-1]["value"])
        self.assertIsNone(self.review["statistics_assessed"][-1]["denominator"])
        policy = git_bytes(COPY_BASE, "localization/TAIWAN_REUSE_POLICY.md").decode("utf-8")
        self.assertIn("不得把所有外地題目一律抓回", policy)
        self.assertIn("不設單一分數或「海外研究一律收錄」規則", policy)

    def test_progress_snapshot_is_bound_to_its_base_and_batch(self):
        before = self.batch["counts_before"]
        after = self.batch["counts_after"]
        baseline_coverage = json.loads(git_bytes(BASE, "localization/tw-edition/coverage.json"))
        baseline_runtime = json.loads(git_bytes(BASE, "localization/tw-edition/runtime.json"))
        baseline_manifest = json.loads(git_bytes(BASE, "localization/manifest.json"))
        baseline_register = json.loads(git_bytes(BASE, REGISTER_PATH))
        source_bundle_existed = subprocess.run(
            ["git", "cat-file", "-e", f"{BASE}:{SOURCE_PATH}"],
            cwd=ROOT,
            capture_output=True,
        ).returncode == 0

        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(before["manifest_entries"], len(baseline_manifest["entries"]))
        self.assertEqual(before["verified_core_entries"], baseline_coverage["core_reviewed_entries"])
        self.assertEqual(before["runtime_items"], len(baseline_runtime["items"]))
        self.assertEqual(before["runtime_sources"], len(baseline_runtime["sources"]))
        self.assertEqual(before["registry_sources"], baseline_coverage["registry_sources"])
        self.assertEqual(before["review_rechecks"], len(baseline_register["substantive_rechecks"]))
        self.assertEqual(before["coverage_json_files"], baseline_coverage["json_files_checked"])
        self.assertEqual(before["unresolved_source_ids"], len(baseline_coverage["unresolved_source_ids"]))
        self.assertEqual(
            before["unresolved_reference_occurrences"],
            baseline_coverage["unresolved_reference_occurrences"],
        )
        self.assertEqual(before["publication_completed_entries"], baseline_coverage["publication_completed_entries"])
        self.assertEqual(before["publication_ready"], baseline_coverage["publication_ready"])

        expected_after = dict(before)
        expected_after["runtime_sources"] += len(self.batch["new_source_ids"])
        expected_after["registry_sources"] += len(self.batch["new_source_ids"])
        expected_after["review_rechecks"] += len(self.batch["items"])
        expected_after["coverage_json_files"] += 1 + int(not source_bundle_existed)
        self.assertEqual(after, expected_after)
        self.assertFalse(after["publication_ready"])

        coverage = read("localization/tw-edition/coverage.json")
        live_counts = {
            "verified_core_entries": coverage["core_reviewed_entries"],
            "runtime_items": len(self.runtime["items"]),
            "runtime_sources": len(self.runtime["sources"]),
            "registry_sources": coverage["registry_sources"],
            "review_rechecks": len(self.register["substantive_rechecks"]),
            "coverage_json_files": coverage["json_files_checked"],
            "publication_completed_entries": coverage["publication_completed_entries"],
        }
        for key, value in live_counts.items():
            self.assertGreaterEqual(value, after[key], key)
        self.assertFalse(coverage["publication_ready"])


if __name__ == "__main__":
    unittest.main()
