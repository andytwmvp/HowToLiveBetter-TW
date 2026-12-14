"""第13章一氧化碳、火場、失溫與蛇咬再審的來源和歷史契約。"""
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
from retroactive_audit import validate_reader_copy_cleanup_history, validate_recheck_history
from reader_copy_test_support import assert_body_version_matches_review_or_cleanup
from recheck_history_assertions import (
    assert_historical_recheck_record,
    assert_recheck_history_reaches_current,
)
from review_contract import validate_runtime

BASE = "f3918aa09f50ebb14df969a7a0756ab0574e3b6b"
DATE = "2026-11-24"
DUE = "2027-02-24"
IDS = ("TW-13-019", "TW-13-024", "TW-13-028", "TW-13-029")
BATCH_PATH = "localization/ch13-co-fire-cold-snake-recheck-20261124.json"
BUNDLE_PATH = "localization/tw-edition/sources/ch13-co-fire-cold-snake-recheck-20261124.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
NEW_SOURCE_IDS = {"ch13_cold_nfa_112"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_at(revision, path, *, json_value=True):
    raw = subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)
    return json.loads(raw) if json_value else raw


class COFireColdSnakeRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.manifest = {row["id"]: row for row in read("localization/manifest.json")["entries"]}
        cls.reviews = {key: read(f"localization/reviews/{key}.json") for key in IDS}
        cls.register = read(REGISTER_PATH)
        cls.batch = read(BATCH_PATH)
        cls.batch_items = {row["id"]: row for row in cls.batch["items"]}
        cls.bundle = read(BUNDLE_PATH)

    def test_append_only_history_hashes_and_sources_match(self):
        baseline_runtime = read_at(BASE, "localization/tw-edition/runtime.json")
        baseline_manifest = {
            row["id"]: row
            for row in read_at(BASE, "localization/manifest.json")["entries"]
        }
        baseline_register = read_at(BASE, REGISTER_PATH)["substantive_rechecks"]
        baseline_coverage = read_at(BASE, "localization/tw-edition/coverage.json")
        coverage = read("localization/tw-edition/coverage.json")
        baseline_items = {row["id"]: row for row in baseline_runtime["items"]}
        baseline_sources = {row["id"]: row for row in baseline_runtime["sources"]}

        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual((self.batch["reviewed_at"], self.batch["review_due_at"]), (DATE, DUE))
        self.assertEqual(set(self.batch_items), set(IDS))
        self.assertEqual(set(self.batch["new_source_ids"]), NEW_SOURCE_IDS)
        self.assertEqual(
            self.register["substantive_rechecks"][:len(baseline_register)],
            baseline_register,
        )
        self.assertEqual(git_history.rewritten_revision(self.bundle["baseline_main_sha"]), BASE)
        self.assertEqual(self.bundle["checked_at"], DATE)
        self.assertEqual({row[0] for row in self.bundle["sources"]}, NEW_SOURCE_IDS)
        before = self.batch["counts_before"]
        after = self.batch["counts_after"]
        self.assertEqual(before["runtime_items"], len(baseline_runtime["items"]))
        self.assertEqual(before["runtime_sources"], len(baseline_runtime["sources"]))
        self.assertEqual(before["source_registry"], baseline_coverage["registry_sources"])
        self.assertEqual(before["coverage_json_files"], baseline_coverage["json_files_checked"])
        self.assertEqual(before["core_completed"], baseline_coverage["publication_completed_entries"])
        self.assertEqual(after["runtime_items"], before["runtime_items"])
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["source_registry"], before["source_registry"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["coverage_json_files"], before["coverage_json_files"] + 2)
        self.assertEqual(after["substantive_rechecks"], before["substantive_rechecks"] + len(IDS))
        # This historical batch predates later source registrations. Its
        # immutable count remains valid, while live coverage may have grown.
        self.assertGreaterEqual(coverage["registry_sources"], after["source_registry"])
        # Later batches add evidence JSON files; retain this batch's historical
        # count while allowing the current repository coverage to increase.
        self.assertGreaterEqual(coverage["json_files_checked"], after["coverage_json_files"])
        self.assertFalse(coverage["publication_ready"])
        self.assertFalse(self.batch["publication_ready"])
        self.assertTrue(self.batch["professional_review"]["required"])
        self.assertFalse(self.batch["professional_review"]["obtained"])
        self.assertEqual(self.batch["professional_review"]["status"], "pending")

        for item_id in IDS:
            with self.subTest(item_id=item_id):
                row = self.batch_items[item_id]
                current = self.items[item_id]
                entry = self.manifest[item_id]
                review = self.reviews[item_id]
                body_path = entry["target_path"]
                body_bytes = (ROOT / body_path).read_bytes()
                body = body_bytes.decode("utf-8")
                body_sha = digest(body_bytes)
                histories = [
                    record for record in self.register["substantive_rechecks"]
                    if record["id"] == item_id and record["reviewed_at"] == DATE
                ]
                self.assertEqual(histories, [row])
                previous_body = read_at(BASE, body_path, json_value=False)
                self.assertEqual(row["previous_body"].encode("utf-8"), previous_body)
                self.assertEqual(row["before_sha256"], digest(previous_body))
                self.assertEqual(
                    row["prior_review_sha256"],
                    digest(read_at(BASE, f"localization/reviews/{item_id}.json", json_value=False)),
                )

                if item_id == "TW-13-028" and current["reviewed_at"] != DATE:
                    _historical_before, historical_reviewed = assert_historical_recheck_record(
                        self, item_id, row
                    )
                    self.assertEqual(
                        digest(historical_reviewed["body"].encode("utf-8")),
                        row["after_sha256"],
                    )
                    self.assertEqual(historical_reviewed["reviewed_at"], DATE)
                    self.assertEqual(historical_reviewed["review_due_at"], DUE)
                    self.assertEqual(historical_reviewed["source_ids"], row["source_ids"])
                    historical_urls = set(re.findall(
                        r"\]\((https?://[^)]+)\)", historical_reviewed["body"]
                    ))
                    historical_source_urls = {
                        self.sources[source_id]["url"]
                        for source_id in historical_reviewed["source_ids"]
                    }
                    self.assertEqual(historical_urls, historical_source_urls)
                    self.assertEqual(
                        {check["url"] for check in row["source_checks"]},
                        historical_source_urls,
                    )

                    current_sha = digest(body_bytes)
                    latest_record = next(
                        record for record in reversed(self.register["substantive_rechecks"])
                        if record["id"] == item_id
                    )
                    assert_recheck_history_reaches_current(self, item_id, row, current_sha)
                    self.assertEqual(current["body"].encode("utf-8"), body_bytes)
                    self.assertEqual(review["target_sha256"], current_sha)
                    self.assertEqual(review["source_reviewed_sha256"], current_sha)
                    self.assertEqual(
                        (current["reviewed_at"], current["review_due_at"]),
                        (latest_record["reviewed_at"], latest_record["review_due_at"]),
                    )
                    self.assertEqual(review["source_ids"], current["source_ids"])
                    self.assertEqual(entry["sources"], current["source_ids"])
                    self.assertEqual(
                        {check["source_id"] for check in review["source_checks"]},
                        set(current["source_ids"]),
                    )
                    self.assertEqual(
                        {check["url"] for check in review["source_checks"]},
                        {self.sources[source_id]["url"] for source_id in current["source_ids"]},
                    )
                    self.assertEqual(row["source_bundle_sha256"], digest(
                        (ROOT / BUNDLE_PATH).read_bytes()
                    ))
                    self.assertTrue(review["professional_review"]["required"])
                    self.assertFalse(review["professional_review"]["obtained"])
                    self.assertEqual(review["professional_review"]["status"], "pending")
                    continue

                assert_body_version_matches_review_or_cleanup(self, item_id, row["after_sha256"], body_sha)
                current_review_sha = digest((ROOT / f"localization/reviews/{item_id}.json").read_bytes())
                cleanups = [record for record in self.register["reader_copy_cleanups"]
                            if record["id"] == item_id and record["before_sha256"] == row["after_sha256"]]
                if cleanups:
                    self.assertEqual(len(cleanups), 1)
                    cleanup = cleanups[0]
                    self.assertEqual(cleanup["prior_review_sha256"], row["review_sha256"])

                    # The substantive review remains the exact source of the
                    # first copy-only edge. Later cleanup rows may append new
                    # reader fields and advance the active review metadata, so
                    # validate this edge from its committed runtime snapshot.
                    historical_edges = audit._historical_reader_copy_edges(ROOT, item_id)
                    exact_edges = [edge for edge in historical_edges if edge[2] == cleanup]
                    self.assertEqual(len(exact_edges), 1)
                    old_item, new_item, _record = exact_edges[0]
                    self.assertEqual(digest(old_item["body"].encode("utf-8")), row["after_sha256"])
                    self.assertEqual(
                        audit._reader_fields_sha256(old_item),
                        cleanup["before_reader_sha256"],
                    )
                    self.assertEqual(digest(new_item["body"].encode("utf-8")), cleanup["after_sha256"])
                    self.assertEqual(
                        audit._reader_fields_sha256(new_item),
                        cleanup["after_reader_sha256"],
                    )

                    # Follow every later append-only cleanup by the complete
                    # body/reader-field SHA pair until it reaches today's
                    # runtime row. This catches detached, skipped, or altered
                    # history edges while allowing metadata-only v6 edits.
                    version = (
                        digest(new_item["body"].encode("utf-8")),
                        audit._reader_fields_sha256(new_item),
                    )
                    target_version = (body_sha, audit._reader_fields_sha256(current))
                    visited = {version}
                    while version != target_version:
                        successors = [
                            (old, new, record)
                            for old, new, record in historical_edges
                            if (
                                digest(old["body"].encode("utf-8")),
                                audit._reader_fields_sha256(old),
                            ) == version
                        ]
                        self.assertEqual(len(successors), 1, f"{item_id} cleanup SHA chain")
                        _old, next_item, next_record = successors[0]
                        self.assertEqual(next_record["before_sha256"], version[0])
                        self.assertEqual(next_record["before_reader_sha256"], version[1])
                        version = (
                            digest(next_item["body"].encode("utf-8")),
                            audit._reader_fields_sha256(next_item),
                        )
                        self.assertNotIn(version, visited, f"{item_id} cleanup SHA chain cycle")
                        visited.add(version)

                    active_cleanup = audit._reader_copy_cleanup_for(
                        ROOT, item_id, body_sha, audit._reader_fields_sha256(current)
                    )
                    self.assertIsNotNone(active_cleanup)
                    validate_reader_copy_cleanup_history(ROOT, active_cleanup, current)
                    reviewed_body_sha = active_cleanup["before_sha256"]
                else:
                    self.assertEqual(row["review_sha256"], current_review_sha)
                    reviewed_body_sha = row["after_sha256"]
                self.assertEqual(row["source_bundle_sha256"], digest((ROOT / BUNDLE_PATH).read_bytes()))
                self.assertEqual(row["status"], "ai_source_rechecked_professional_pending")
                self.assertEqual(row["professional_review"]["status"], "pending")
                self.assertEqual(current["body"], body)
                self.assertEqual((current["reviewed_at"], current["review_due_at"]), (DATE, DUE))
                self.assertEqual(review["target_sha256"], body_sha)
                self.assertEqual(review["source_reviewed_sha256"], reviewed_body_sha)
                self.assertEqual(review["source_checks"], row["source_checks"])
                self.assertEqual(review["limits"], row["limits"])
                self.assertEqual(review["prior_review_sha256"], row["prior_review_sha256"])
                self.assertEqual(review["source_ids"], current["source_ids"])
                self.assertEqual(row["source_ids"], current["source_ids"])
                self.assertEqual(entry["sources"], current["source_ids"])
                self.assertEqual(entry["verified_at"], DATE)
                self.assertTrue(review["professional_review"]["required"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(review["professional_review"]["status"], "pending")

                expected_urls = {self.sources[sid]["url"] for sid in current["source_ids"]}
                body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", body))
                review_urls = {check["url"] for check in row["source_checks"]}
                self.assertEqual(body_urls, expected_urls)
                self.assertEqual(review_urls, expected_urls)
                self.assertEqual(
                    {check["source_id"] for check in row["source_checks"]},
                    set(current["source_ids"]),
                )
                self.assertNotRegex(body, r"(?:本批|本次再審|AI來源實質再審|專業審閱仍待取得|\bPR\s*#|CI\s*(?:成功|通過))")
                validate_recheck_history(ROOT, row, current)

        for source_id, old_source in baseline_sources.items():
            self.assertEqual(self.sources[source_id], old_source)

    def test_safety_actions_and_taiwan_call_routing_are_explicit(self):
        co = self.items["TW-13-019"]["body"]
        self.assertIn("先把自己與能自行移動的人帶到室外", co)
        self.assertIn("再立即撥119", co)
        self.assertIn("不要為了開窗、關設備、取物或查看警報來源而停留或折返", co)
        self.assertIn("不能為了關瓦斯、取物品或拉出昏迷者而冒險重返", co)

        fire = self.items["TW-13-024"]["body"]
        self.assertIn("沿仍安全的路線撤離", fire)
        self.assertIn("不延誤撤離下代為撥119", fire)
        self.assertIn("退到未起火、能關門的相對安全空間，關門後立即打119", fire)

        cold = self.items["TW-13-028"]["body"]
        self.assertIn("立即直撥119", cold)
        self.assertIn("若無法接通119，且現場有任一家電信業者訊號，可試撥112", cold)
        self.assertIn("聽到語音後按9轉119", cold)
        self.assertIn("112須經語音轉接，可能比直接撥119久", cold)
        self.assertIn("完全沒有任何電信業者訊號時，手機無法保證接通", cold)

        snake = self.items["TW-13-029"]["body"]
        self.assertIn("不為辨識蛇而延誤求醫", snake)
        self.assertIn("不是即時庫存", snake)
        self.assertIn("不要為了查名單或找血清延誤就醫", snake)

    def test_statistics_keep_scope_denominators_and_data_limits(self):
        for item_id in IDS:
            rows = self.batch_items[item_id]["statistics_assessed"]
            if item_id == "TW-13-028":
                self.assertEqual(rows, [])
                self.assertIn("全國失溫病例數和暴露分母", self.batch_items[item_id]["frequency_assessment"])
                continue
            self.assertTrue(rows)
            for row in rows:
                for field in (
                    "unit", "period", "scope", "population", "numerator", "denominator_definition",
                    "event_definition", "data_type", "source_id", "accessed_at", "limitations",
                ):
                    self.assertTrue(row.get(field), (item_id, field))
                self.assertEqual(row["accessed_at"], DATE)
                self.assertIn(row["source_id"], self.items[item_id]["source_ids"])

        co = self.batch_items["TW-13-019"]["statistics_assessed"][0]
        self.assertIsNone(co["denominator"])
        self.assertIn("22件事故", co["value"])
        self.assertIn("5人死亡", co["value"])
        self.assertIn("59人送醫", co["value"])
        self.assertIn("不能換算個人發生率", co["limitations"])

        fire = self.batch_items["TW-13-024"]["statistics_assessed"][0]
        self.assertIsNone(fire["denominator"])
        self.assertIn("2021至2025年", fire["period"])
        self.assertIn("回覆403", fire["data_type"])
        self.assertIn("官方搜尋索引", fire["data_type"])

        snake = self.batch_items["TW-13-029"]["statistics_assessed"][0]
        self.assertEqual((snake["numerator"], snake["denominator"]), (9, 4893))
        self.assertIn("使用抗蛇毒血清", snake["denominator_definition"])
        self.assertIn("不能代表全部蛇咬者", snake["limitations"])


if __name__ == "__main__":
    unittest.main()
