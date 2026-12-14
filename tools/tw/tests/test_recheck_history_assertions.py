"""Shared chapter-row history checks reject omissions and inconsistent publications."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history

from recheck_history_assertions import (
    assert_chapter_entries_preserved_or_rechecked,
    assert_tracked_formal_items_follow_append_only_rechecks,
)

BASE = "50b6267821129b8db0d366ac93ba1729d93ff148"
CHAPTER_PATH = "localization/tw-edition/chapters/02.json"
RUNTIME_PATH = "localization/tw-edition/runtime.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
ITEM_ID = "TW-02-036"


def json_at(revision, path):
    return json.loads(subprocess.check_output(
        ["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT
    ))


def by_id(rows):
    return {row["id"]: row for row in rows}


class ChapterRowHistoryAssertionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_chapter = json_at(BASE, CHAPTER_PATH)
        cls.current_chapter = json_at("HEAD", CHAPTER_PATH)
        cls.base_runtime = json_at(BASE, RUNTIME_PATH)
        cls.current_runtime = json_at("HEAD", RUNTIME_PATH)
        cls.base_register = json_at(BASE, REGISTER_PATH)
        cls.current_register = json_at("HEAD", REGISTER_PATH)

    def _published_draft_case(self, current_items=None):
        old_row = next(row for row in self.base_chapter["entries"] if row[0] == 36)
        current_row = next(row for row in self.current_chapter["entries"] if row[0] == 36)
        baseline_items = by_id(self.base_runtime["items"])
        current_items = current_items or by_id(self.current_runtime["items"])
        return assert_chapter_entries_preserved_or_rechecked(
            self,
            chapter_number=2,
            baseline_entries=[old_row],
            current_entries=[current_row],
            baseline_items=baseline_items,
            current_items=current_items,
            baseline_rechecks=self.base_register["substantive_rechecks"],
            current_rechecks=self.current_register["substantive_rechecks"],
        )

    def test_first_publication_is_allowed_when_the_original_draft_hash_and_sources_match(self):
        self.assertEqual(self._published_draft_case(), {ITEM_ID})

    def test_first_publication_with_inconsistent_sources_is_rejected(self):
        current_items = by_id(self.current_runtime["items"])
        current_items[ITEM_ID] = dict(current_items[ITEM_ID], source_ids=[])
        with self.assertRaises(AssertionError):
            self._published_draft_case(current_items)

    def test_missing_chapter_row_is_rejected(self):
        with self.assertRaises(AssertionError):
            assert_chapter_entries_preserved_or_rechecked(
                self,
                chapter_number=2,
                baseline_entries=[[36, "title", "summary", "steps"]],
                current_entries=[],
                baseline_items={},
                current_items={},
                baseline_rechecks=[],
                current_rechecks=[],
            )

    def test_tracked_formal_update_requires_matching_appended_recheck(self):
        baseline = [
            {
                "id": "TW-13-022",
                "prior_reviewer_date": "2026-11-10",
                "prior_source_ids": ["old-source"],
                "new_standard_substantive_review": "pending",
            },
            {"id": "TW-24-001", "prior_reviewer_date": "2026-11-01"},
        ]
        current = [
            {
                "id": "TW-13-022",
                "prior_reviewer_date": "2026-12-01",
                "prior_source_ids": ["new-source"],
                "new_standard_substantive_review": "ai_source_rechecked_professional_pending",
            },
            {"id": "TW-24-001", "prior_reviewer_date": "2026-11-01"},
        ]
        appended = [{
            "id": "TW-13-022",
            "reviewed_at": "2026-12-01",
            "source_ids": ["new-source"],
            "status": "ai_source_rechecked_professional_pending",
        }]
        self.assertEqual(
            assert_tracked_formal_items_follow_append_only_rechecks(
                self, baseline, current, appended
            ),
            {"TW-13-022"},
        )

    def test_tracked_formal_update_without_matching_recheck_is_rejected(self):
        baseline = [{"id": "TW-13-022", "prior_reviewer_date": "2026-11-10"}]
        current = [{"id": "TW-13-022", "prior_reviewer_date": "2026-12-01"}]
        with self.assertRaises(AssertionError):
            assert_tracked_formal_items_follow_append_only_rechecks(
                self, baseline, current, []
            )

    def test_tracked_source_ids_must_match_latest_recheck(self):
        baseline = [{"id": "TW-13-022", "prior_source_ids": ["old-source"]}]
        current = [{"id": "TW-13-022", "prior_source_ids": ["wrong-source"]}]
        appended = [{
            "id": "TW-13-022",
            "source_ids": ["new-source"],
            "status": "ai_source_rechecked_professional_pending",
        }]
        with self.assertRaises(AssertionError):
            assert_tracked_formal_items_follow_append_only_rechecks(
                self, baseline, current, appended
            )

    def test_tracked_existing_item_must_follow_latest_recheck_not_any_older_record(self):
        baseline = [{
            "id": "TW-13-032",
            "prior_reviewer_date": "2026-10-18",
            "prior_source_ids": ["original-source"],
        }]
        current = [{
            "id": "TW-13-032",
            "prior_reviewer_date": "2026-11-06",
            "prior_source_ids": ["intermediate-source"],
        }]
        appended = [
            {
                "id": "TW-13-032",
                "reviewed_at": "2026-11-06",
                "source_ids": ["intermediate-source"],
                "status": "ai_source_rechecked_professional_pending",
            },
            {
                "id": "TW-13-032",
                "reviewed_at": "2026-12-13",
                "source_ids": ["latest-source"],
                "status": "ai_source_rechecked_professional_pending",
            },
        ]
        with self.assertRaises(AssertionError):
            assert_tracked_formal_items_follow_append_only_rechecks(
                self, baseline, current, appended
            )

    def test_tracked_existing_item_rejects_unrecorded_title_change(self):
        baseline = [{"id": "TW-13-032", "title": "雷擊安全"}]
        current = [{"id": "TW-13-032", "title": "其他內容"}]
        appended = [{
            "id": "TW-13-032",
            "reviewed_at": "2026-12-13",
            "source_ids": ["latest-source"],
        }]
        with self.assertRaises(AssertionError):
            assert_tracked_formal_items_follow_append_only_rechecks(
                self, baseline, current, appended
            )


if __name__ == "__main__":
    unittest.main()
