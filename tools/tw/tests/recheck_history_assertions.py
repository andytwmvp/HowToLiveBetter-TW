"""歷史再審批次的不可變 Git 版本核對輔助函式。"""
import hashlib
import json
import subprocess
from pathlib import Path

from retroactive_audit import assert_preserved_or_rechecked, documented_revision
from reader_copy_test_support import assert_body_version_matches_review_or_cleanup

ROOT = Path(__file__).resolve().parents[3]


def assert_append_only_rechecks(testcase, baseline_rows, current_rows, *, expected_rows=()):
    """Keep a historical prefix immutable while allowing later rechecks to append."""
    testcase.assertGreaterEqual(len(current_rows), len(baseline_rows))
    testcase.assertEqual(current_rows[:len(baseline_rows)], baseline_rows)
    appended = current_rows[len(baseline_rows):]
    for row in expected_rows:
        testcase.assertEqual(appended.count(row), 1, row.get("id"))
    return appended


def assert_recheck_records_match_prior_runtime(testcase, records, *, root=ROOT):
    """Bind each recheck's before hash to the exact runtime it names.

    A pinned baseline can differ from the immediately reviewed body when an
    append-only reader-copy cleanup happened in between. The record's
    ``prior_revision`` is authoritative for that edge.
    """
    for record in records:
        prior_runtime = _json_at(
            root, record["prior_revision"], "localization/tw-edition/runtime.json"
        )
        prior_item = next(
            (item for item in prior_runtime["items"] if item["id"] == record["id"]),
            None,
        )
        testcase.assertIsNotNone(prior_item, record["id"])
        prior_sha = hashlib.sha256(prior_item["body"].encode("utf-8")).hexdigest()
        testcase.assertEqual(record["before_sha256"], prior_sha, record["id"])


def assert_tracked_formal_items_follow_append_only_rechecks(
    testcase, baseline_rows, current_rows, appended_rechecks
):
    """Allow a tracked review summary to change only when history was appended.

    Older first-publication tests compare repository state across a pinned
    baseline. This keeps those tests valid as unrelated, legitimate historical
    rechecks are appended later, while rejecting unsupported summary edits.
    """
    baseline_ids = [row["id"] for row in baseline_rows]
    current_ids = [row["id"] for row in current_rows]
    testcase.assertEqual(len(baseline_ids), len(set(baseline_ids)))
    testcase.assertEqual(len(current_ids), len(set(current_ids)))
    testcase.assertEqual(current_ids, baseline_ids)

    baseline_by_id = {row["id"]: row for row in baseline_rows}
    current_by_id = {row["id"]: row for row in current_rows}
    appended_by_id = {}
    for record in appended_rechecks:
        appended_by_id.setdefault(record["id"], []).append(record)

    changed_ids = {
        item_id for item_id in baseline_ids
        if baseline_by_id[item_id] != current_by_id[item_id]
    }
    for item_id in changed_ids:
        records = appended_by_id.get(item_id, [])
        testcase.assertTrue(records, f"{item_id} 追蹤摘要變更沒有追加再審紀錄")
        latest = records[-1]
        current = current_by_id[item_id]
        if latest.get("reviewed_at") is not None:
            testcase.assertEqual(current.get("prior_reviewer_date"), latest["reviewed_at"], item_id)
        if latest.get("source_ids") is not None:
            testcase.assertEqual(current.get("prior_source_ids"), latest["source_ids"], item_id)
        if latest.get("status") is not None:
            testcase.assertEqual(
                current.get("new_standard_substantive_review"), latest["status"], item_id
            )
    return changed_ids


def assert_chapter_entries_preserved_or_rechecked(
    testcase,
    *,
    chapter_number,
    baseline_entries,
    current_entries,
    baseline_items,
    current_items,
    baseline_rechecks,
    current_rechecks,
):
    """Allow a structured row to change only with a hash-linked later recheck.

    This keeps old batch tests independent of future item IDs while still
    checking row inventory, append-only history, and the exact body hash chain
    behind every changed row.
    """
    baseline_rows = {row[0]: row for row in baseline_entries}
    current_rows = {row[0]: row for row in current_entries}
    testcase.assertEqual(set(current_rows), set(baseline_rows))
    appended = assert_append_only_rechecks(
        testcase, baseline_rechecks, current_rechecks
    )
    by_id = {}
    for record in appended:
        by_id.setdefault(record["id"], []).append(record)

    changed_ids = set()
    for number, old_row in baseline_rows.items():
        new_row = current_rows[number]
        if new_row == old_row:
            continue
        item_id = f"TW-{chapter_number:02d}-{int(number):03d}"
        old_item = baseline_items.get(item_id)
        new_item = current_items.get(item_id)
        testcase.assertIsNotNone(new_item, f"{item_id} 缺少目前 runtime 條目")
        if old_item is None:
            _assert_draft_was_published_with_its_structured_hash(
                testcase, item_id, old_row, new_item
            )
            changed_ids.add(item_id)
            continue
        records = by_id.get(item_id, [])
        assert_preserved_or_rechecked(testcase, old_item, new_item)

        # A reader-copy-only correction is recorded separately from a
        # substantive recheck. The audit helper above proves that exact cleanup
        # edge when no later substantive review exists.
        if not records:
            changed_ids.add(item_id)
            continue

        old_sha = hashlib.sha256(old_item["body"].encode("utf-8")).hexdigest()
        new_sha = hashlib.sha256(new_item["body"].encode("utf-8")).hexdigest()
        testcase.assertEqual(records[0]["before_sha256"], old_sha, item_id)
        for previous, following in zip(records, records[1:]):
            testcase.assertEqual(following["before_sha256"], previous["after_sha256"], item_id)
        assert_body_version_matches_review_or_cleanup(
            testcase, item_id, records[-1]["after_sha256"], new_sha
        )
        changed_ids.add(item_id)

    return changed_ids


def _assert_draft_was_published_with_its_structured_hash(testcase, item_id, old_row, item):
    """Verify a draft row changed as its first reviewed runtime publication."""
    manifest = json.loads((ROOT / "localization/manifest.json").read_text(encoding="utf-8"))
    entry = next(row for row in manifest["entries"] if row["id"] == item_id)
    review = json.loads(
        (ROOT / f"localization/reviews/{item_id}.json").read_text(encoding="utf-8")
    )
    body = item["body"].encode("utf-8")
    body_sha = hashlib.sha256(body).hexdigest()
    row_sha = hashlib.sha256(
        json.dumps(old_row, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    testcase.assertEqual(entry["status"], "verified", item_id)
    testcase.assertEqual(entry["target_path"], item["target_path"], item_id)
    testcase.assertEqual(entry["sources"], item["source_ids"], item_id)
    testcase.assertEqual(review["target_path"], item["target_path"], item_id)
    testcase.assertEqual(review["source_ids"], item["source_ids"], item_id)
    testcase.assertEqual(review["target_sha256"], body_sha, item_id)
    testcase.assertRegex(review["source_reviewed_sha256"], r"^[0-9a-f]{64}$", item_id)
    testcase.assertEqual(
        {row["source_id"] for row in review["source_checks"]},
        set(item["source_ids"]),
        item_id,
    )
    testcase.assertEqual((ROOT / item["target_path"]).read_bytes(), body, item_id)
    prior_draft_hashes = {
        review.get("prior_structured_draft_sha256"),
        review.get("prior_chapter_draft_sha256"),
    }
    testcase.assertIn(row_sha, prior_draft_hashes, f"{item_id} 首次發布審閱未綁定舊結構草稿")


def _json_at(root, revision, path):
    raw = subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=root)
    return json.loads(raw)


def _blob_at(root, revision, path):
    return subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=root)


def assert_historical_recheck_edge(testcase, root, record, *, merged_revision):
    """驗證歷史批次的前後正文、原審閱、來源及批次審閱快照。"""
    key = record["id"]
    old_runtime = _json_at(root, record["prior_revision"], "localization/tw-edition/runtime.json")
    new_runtime = _json_at(root, merged_revision, "localization/tw-edition/runtime.json")
    old_item = next(item for item in old_runtime["items"] if item["id"] == key)
    new_item = next(item for item in new_runtime["items"] if item["id"] == key)
    old_review = _blob_at(root, record["prior_revision"], f"localization/reviews/{key}.json")
    new_review = _json_at(root, merged_revision, f"localization/reviews/{key}.json")

    testcase.assertEqual(
        hashlib.sha256(old_review).hexdigest(), record["prior_review_sha256"]
    )
    testcase.assertEqual(
        hashlib.sha256(old_item["body"].encode("utf-8")).hexdigest(),
        record["before_sha256"],
    )
    testcase.assertEqual(
        hashlib.sha256(new_item["body"].encode("utf-8")).hexdigest(),
        record["after_sha256"],
    )
    testcase.assertTrue(documented_revision(old_item, new_item, record))
    testcase.assertEqual(new_review["target_sha256"], record["after_sha256"])
    testcase.assertEqual(new_review["source_checks"], record["source_checks"])
    testcase.assertEqual(new_review["limits"], record["limits"])
