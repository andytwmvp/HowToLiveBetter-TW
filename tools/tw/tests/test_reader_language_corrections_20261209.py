"""Pin verified 2026-12-09 Taiwanese wording corrections."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import git_history
from ci_language_policy import audit_drafts, base as language_base
import retroactive_audit as audit
from publication_growth_test_support import (
    assert_coverage_matches_first_publications,
    first_publication_ids,
)

BASE = "b2868e20d04a66055eb0b05f0aca4422dfd67b3f"
CLEANUP_SNAPSHOT = "415f00410d061095203cf64c2273ccd2a65c20c8"
# This maintainer-only report was intentionally purged from every rewritten
# Git branch. The historical coverage snapshot still counted it before the
# purge, so include it when reconciling that snapshot to its filtered tree.
HISTORY_PURGED_MAINTAINER_JSON = {
    "localization/traditionalization-report.json",
}
FIRST_PUBLICATION_IDS = first_publication_ids(ROOT)
REGISTER = "localization/retroactive-review-register-20261019.json"
EDITS = {
    "TW-01-030": [(
        "body",
        "從疾管署PEP頁面查目前服務院所及急門診時段；服務院所及門診時段依各院公告",
        "從疾管署的 PEP 頁面查詢服務院所，並向院所確認可提供 PEP 評估的就醫方式與時間",
        1,
    )],
    "TW-13-001": [(
        "body",
        "開擴音並留在線上，說明地址、樓層和患者狀況",
        "開擴音並保持通話，聽從派遣員指示並說明地址、樓層和患者狀況",
        1,
    )],
    "TW-19-012": [(
        "body",
        "或網絡醫院的職業醫學服務",
        "或職業傷病診治網絡醫院提供的職業醫學服務",
        1,
    )],
    "TW-NAV-011": [(
        "body",
        "自營工作者",
        "自營作業者",
        1,
    )],
}


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_blob(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class ReaderLanguageCorrections20261209Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = load_json("localization/tw-edition/runtime.json")
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.register = load_json(REGISTER)
        cls.base_runtime = json.loads(git_blob(BASE, "localization/tw-edition/runtime.json"))
        cls.base_items = {row["id"]: row for row in cls.base_runtime["items"]}
        cls.base_register = json.loads(git_blob(BASE, REGISTER))
        snapshot = json.loads(git_blob(CLEANUP_SNAPSHOT, "localization/tw-edition/runtime.json"))
        cls.cleanup_items = {row["id"]: row for row in snapshot["items"]}

    def test_exact_edits_replay_and_markdown_runtime_hashes_match(self):
        for item_id, edits in EDITS.items():
            with self.subTest(item_id=item_id):
                old = self.base_items[item_id]
                current = self.items[item_id]
                expected = dict(old)
                for field, before, after, count in edits:
                    self.assertEqual(expected[field].count(before), count)
                    expected[field] = expected[field].replace(before, after)
                self.assertEqual(self.cleanup_items[item_id], expected)
                audit.assert_preserved_or_rechecked(self, expected, current)
                self.assertEqual(
                    (ROOT / current["target_path"]).read_text(encoding="utf-8"),
                    current["body"],
                )
                self.assertEqual(
                    digest(current["body"].encode("utf-8")),
                    load_json(f"localization/reviews/{item_id}.json")["target_sha256"],
                )

    def test_cleanup_history_is_append_only_and_preserves_source_and_review_conclusions(self):
        old_rows = self.base_register["reader_copy_cleanups"]
        rows = self.register["reader_copy_cleanups"]
        self.assertEqual(rows[:len(old_rows)], old_rows)
        appended = rows[len(old_rows):]
        records = {row["id"]: row for row in appended if git_history.rewritten_revision(row.get("prior_revision")) == BASE}
        self.assertEqual(set(records), set(EDITS))
        self.assertEqual([row["id"] for row in appended], sorted(EDITS))

        for item_id, edits in EDITS.items():
            with self.subTest(item_id=item_id):
                record = records[item_id]
                self.assertEqual(record["transform"], "reader_copy_cleanup_v6")
                self.assertEqual(
                    record["edits"],
                    [
                        {"field": field, "from": before, "to": after, "occurrences": count}
                        for field, before, after, count in edits
                    ],
                )
                old = self.base_items[item_id]
                current = self.cleanup_items[item_id]
                self.assertEqual(old["source_ids"], current["source_ids"])
                self.assertTrue(audit.documented_reader_item_cleanup(old, current, record))
                audit.validate_reader_copy_cleanup_history(ROOT, record, current, snapshot_revision=CLEANUP_SNAPSHOT)

                review_path = f"localization/reviews/{item_id}.json"
                previous_review_raw = git_blob(BASE, review_path)
                previous_review = json.loads(previous_review_raw)
                review = json.loads(git_blob(CLEANUP_SNAPSHOT, review_path))
                expected_review = dict(previous_review)
                expected_review["target_sha256"] = record["after_sha256"]
                expected_review["source_reviewed_sha256"] = record["before_sha256"]
                expected_review["reader_copy_cleanup"] = {
                    key: record[key]
                    for key in (
                        "transform", "before_sha256", "after_sha256",
                        "before_reader_sha256", "after_reader_sha256",
                    )
                }
                self.assertEqual(review, expected_review)
                for field in ("reviewed_at", "review_due_at", "source_checks", "limits", "professional_review"):
                    if field in previous_review:
                        self.assertEqual(review.get(field), previous_review[field])

    def test_copy_only_corrections_preserve_source_registry_coverage_and_manifest_contracts(self):
        base_sources = self.base_runtime["sources"]
        current_sources = self.runtime["sources"]
        self.assertEqual(current_sources[:len(base_sources)], base_sources)
        appended_sources = current_sources[len(base_sources):]
        latest_helmet_review = load_json("localization/reviews/TW-01-002.json")
        helmet_recheck = next(
            record
            for record in reversed(self.register["substantive_rechecks"])
            if record["id"] == "TW-01-002"
            and record.get("after_sha256") == latest_helmet_review["target_sha256"]
        )
        appended_source_ids = {source["id"] for source in appended_sources}
        helmet_source_ids = set(helmet_recheck["new_source_ids"])
        base_source_ids = {source["id"] for source in base_sources}
        self.assertEqual(len(appended_source_ids), len(appended_sources))
        self.assertEqual(len(helmet_source_ids), len(helmet_recheck["new_source_ids"]))
        self.assertTrue(helmet_source_ids.isdisjoint(base_source_ids))
        self.assertTrue(helmet_source_ids.issubset(appended_source_ids))
        base_manifest = json.loads(git_blob(BASE, "localization/manifest.json"))
        current_manifest = load_json("localization/manifest.json")
        base_entries = {row["id"]: row for row in base_manifest["entries"]}
        current_entries = {row["id"]: row for row in current_manifest["entries"]}
        self.assertEqual(set(current_entries), set(base_entries))

        rechecks_by_id = {}
        for record in self.register["substantive_rechecks"]:
            rechecks_by_id.setdefault(record["id"], []).append(record)
        for item_id, before in base_entries.items():
            after = current_entries[item_id]
            if item_id in FIRST_PUBLICATION_IDS:
                continue
            with self.subTest(item_id=item_id):
                changed_fields = {
                    key for key in before if before[key] != after.get(key)
                }
                self.assertLessEqual(changed_fields, {"sources", "verified_at"})
                self.assertEqual(after["target_path"], before["target_path"])
                self.assertEqual(after["status"], before["status"])
                if not changed_fields:
                    continue

                body = (ROOT / after["target_path"]).read_bytes()
                body_sha = digest(body)
                review_path = f"localization/reviews/{item_id}.json"
                review = load_json(review_path)
                self.assertEqual(review["target_sha256"], body_sha)
                self.assertEqual(after["sources"], review["source_ids"])
                self.assertEqual(after["verified_at"], review["reviewed_at"])
                matching_rechecks = [
                    record
                    for record in rechecks_by_id.get(item_id, [])
                    if record.get("after_sha256") == body_sha
                    and record.get("review_path") == review_path
                ]
                self.assertTrue(
                    matching_rechecks,
                    f"{item_id} manifest change lacks a matching substantive recheck",
                )
                self.assertTrue(
                    any(
                        record.get("source_ids") == after["sources"]
                        and record.get("reviewed_at") == after["verified_at"]
                        for record in matching_rechecks
                    ),
                    f"{item_id} source/date update is not recorded by its substantive review",
                )

        base_coverage = json.loads(git_blob(BASE, "localization/tw-edition/coverage.json"))
        current_coverage = load_json("localization/tw-edition/coverage.json")
        self.assertEqual(current_coverage, audit_drafts())
        base_json_files = set(
            path
            for path in subprocess.check_output(
                ["git", "ls-tree", "-r", "--name-only", BASE], cwd=ROOT, text=True
            ).splitlines()
            if path.endswith(".json")
        )
        current_json_files = {
            path for path in language_base.current_files() if path.endswith(".json")
        }
        self.assertTrue(HISTORY_PURGED_MAINTAINER_JSON.isdisjoint(base_json_files))
        self.assertTrue(
            all(
                subprocess.run(
                    ["git", "check-ignore", "-q", path], cwd=ROOT, check=False
                ).returncode
                == 0
                for path in HISTORY_PURGED_MAINTAINER_JSON
            ),
            "history-purged maintainer JSON must remain local-only",
        )
        historical_json_inventory = base_json_files | HISTORY_PURGED_MAINTAINER_JSON
        self.assertEqual(
            base_coverage["json_files_checked"], len(historical_json_inventory)
        )
        self.assertEqual(
            current_coverage["json_files_checked"] - base_coverage["json_files_checked"],
            len(current_json_files - historical_json_inventory)
            - len(historical_json_inventory - current_json_files),
        )
        self.assertEqual(
            current_coverage["registry_sources"],
            base_coverage["registry_sources"] + len(appended_sources),
        )
        assert_coverage_matches_first_publications(self, current_coverage, base_coverage, ROOT)

    def test_copy_only_corrections_preserve_the_substantive_history_chain(self):
        for item_id in EDITS:
            with self.subTest(item_id=item_id):
                audit.assert_preserved_or_rechecked(
                    self, self.base_items[item_id], self.items[item_id]
                )

    def test_reviewed_taiwan_terms_are_explicit(self):
        self.assertIn("疾管署的 PEP 頁面", self.items["TW-01-030"]["body"])
        self.assertIn("可提供 PEP 評估的就醫方式與時間", self.items["TW-01-030"]["body"])
        self.assertIn("保持通話，聽從派遣員指示", self.items["TW-13-001"]["body"])
        self.assertIn("職業傷病診治網絡醫院", self.items["TW-19-012"]["body"])
        self.assertIn("自營作業者", self.items["TW-NAV-011"]["body"])
        self.assertNotIn("自營工作者", self.items["TW-NAV-011"]["body"])


if __name__ == "__main__":
    unittest.main()
