"""歷史再審批次的不可變 Git 版本核對輔助函式。"""
import hashlib
import json
import subprocess
from pathlib import Path

import retroactive_audit as audit
from retroactive_audit import (
    _historical_reader_copy_edges,
    _historical_recheck_edges,
    assert_preserved_or_rechecked,
    documented_revision,
)
import git_history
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


def assert_manifest_preserved_or_reader_title_cleanup(
    testcase, baseline_entry, current_entry, runtime_item, *, root=ROOT
):
    """Allow a manifest title only when the active copy-cleanup records it exactly."""
    # Older manifests stored URLs. A recheck may store the corresponding
    # registered IDs. Compare their exact URLs before checking other fields.
    old_sources = baseline_entry.get("sources", [])
    new_sources = current_entry.get("sources", [])
    if (old_sources and old_sources[0].startswith("http") and new_sources
            and not new_sources[0].startswith("http")):
        testcase.assertIsNotNone(runtime_item)
        testcase.assertEqual(new_sources, runtime_item["source_ids"])
        registry = audit.load(root, "localization/tw-edition/runtime.json")["sources"]
        urls = {source["id"]: source["url"] for source in registry}
        current_entry = dict(current_entry, sources=[urls[key] for key in new_sources])
    changed = {
        key for key in set(baseline_entry) | set(current_entry)
        if baseline_entry.get(key) != current_entry.get(key)
    }
    if not changed:
        return
    testcase.assertIsNotNone(runtime_item)
    testcase.assertEqual(current_entry.get("title"), runtime_item.get("title"))

    body_sha = hashlib.sha256(runtime_item["body"].encode("utf-8")).hexdigest()
    cleanup = audit._reader_copy_cleanup_for(
        root,
        runtime_item["id"],
        body_sha,
        audit._reader_fields_sha256(runtime_item),
    )
    records = [
        record for _old, _new, record in _historical_recheck_edges(root, runtime_item["id"])
        if record.get("after_sha256") == body_sha
    ]
    if records:
        testcase.assertTrue(changed <= {"title", "sources"}, changed)
        # A substantive recheck can also replace the reader title. Verify the
        # exact prior manifest and runtime named by its committed review.
        testcase.assertEqual(len(records), 1, runtime_item["id"])
        record = records[0]
        revision = git_history.rewritten_revision(record["prior_revision"])
        prior_manifest = _json_at(root, revision, "localization/manifest.json")
        prior_entry = next(e for e in prior_manifest["entries"] if e["id"] == runtime_item["id"])
        for key in set(prior_entry) | set(baseline_entry):
            if key not in {"title", "sources", "verified_at"}:
                testcase.assertEqual(prior_entry.get(key), baseline_entry.get(key), key)
        testcase.assertEqual(current_entry.get("title"), runtime_item.get("title"))
        testcase.assertEqual(current_entry.get("verified_at"), record["reviewed_at"])
        testcase.assertEqual(runtime_item["source_ids"], record["source_ids"])
        prior_runtime = _json_at(root, revision, "localization/tw-edition/runtime.json")
        prior_item = next(e for e in prior_runtime["items"] if e["id"] == runtime_item["id"])
        if prior_entry.get("title") != baseline_entry.get("title"):
            prior_sha = hashlib.sha256(prior_item["body"].encode("utf-8")).hexdigest()
            prior_cleanup = audit._reader_copy_cleanup_for(
                root, runtime_item["id"], prior_sha, audit._reader_fields_sha256(prior_item)
            )
            testcase.assertIsNotNone(prior_cleanup, runtime_item["id"])
            before_copy = audit.validate_reader_copy_cleanup_history(
                root, prior_cleanup, prior_item, snapshot_revision=revision
            )
            if baseline_entry.get("title") is not None:
                testcase.assertEqual(before_copy.get("title"), baseline_entry["title"])
            testcase.assertEqual(prior_entry.get("title"), prior_item["title"])
        testcase.assertEqual(prior_entry["verified_at"], prior_item["reviewed_at"])
        prior_sources = {s["id"]: s["url"] for s in prior_runtime["sources"]}
        testcase.assertIn(prior_entry["sources"], (
            prior_item["source_ids"], [prior_sources[s] for s in prior_item["source_ids"]],
        ))
        testcase.assertEqual(
            hashlib.sha256(prior_item["body"].encode("utf-8")).hexdigest(),
            record["before_sha256"],
        )
        assert_preserved_or_rechecked(testcase, prior_item, runtime_item)
        return
    testcase.assertEqual(changed, {"title"})
    testcase.assertIsNotNone(cleanup, runtime_item["id"])
    title_edits = [edit for edit in cleanup.get("edits", []) if edit.get("field") == "title"]
    testcase.assertEqual(len(title_edits), 1, runtime_item["id"])
    previous = audit.validate_reader_copy_cleanup_history(root, cleanup, runtime_item)
    testcase.assertEqual(previous.get("title"), title_edits[0].get("from"))
    testcase.assertEqual(runtime_item.get("title"), title_edits[0].get("to"))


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


def assert_reviewed_body_chain(testcase, item_id, start_sha, end_sha, *, root=ROOT):
    """Require ordered, committed reader-copy edits between adjacent reviews.

    Substantive review edges must be checked by the caller as separate events;
    they cannot fill a gap in a reader-copy-only interval.
    """
    testcase.assertRegex(start_sha, r"^[0-9a-f]{64}$", item_id)
    testcase.assertRegex(end_sha, r"^[0-9a-f]{64}$", item_id)
    if start_sha == end_sha:
        return
    register_path = "localization/retroactive-review-register-20261019.json"
    register = audit.load(root, register_path)
    item_rechecks = [
        row for row in register.get("substantive_rechecks", [])
        if row.get("id") == item_id
    ]
    starts = [row for row in item_rechecks if row.get("after_sha256") == start_sha]
    ends = [row for row in item_rechecks if row.get("before_sha256") == end_sha]
    testcase.assertEqual(len(ends), 1, f"{item_id} 結束實質再審紀錄須唯一")
    if not starts:
        # A first publication can have a committed copy-only edit before its
        # first substantive recheck. Prove that exact chain at the recheck's
        # immutable base, including the full reader objects and ancestry.
        end_base = git_history.rewritten_revision(ends[0]["prior_revision"])
        base_runtime = _json_at(root, end_base, "localization/tw-edition/runtime.json")
        base_item = next(item for item in base_runtime["items"] if item["id"] == item_id)
        copy_edges = _historical_reader_copy_edges(root, item_id)
        current = base_item
        visited = set()
        while hashlib.sha256(current["body"].encode()).hexdigest() != start_sha:
            digest = hashlib.sha256(current["body"].encode()).hexdigest()
            testcase.assertNotIn(digest, visited, f"{item_id} 文字校正歷史循環")
            visited.add(digest)
            matches = [(old, new, row) for old, new, row in copy_edges if new == current]
            testcase.assertEqual(len(matches), 1, f"{item_id} 中間文字校正須有唯一已驗證快照")
            old, _new, row = matches[0]
            testcase.assertEqual(
                subprocess.run(["git", "merge-base", "--is-ancestor",
                                git_history.rewritten_revision(row["prior_revision"]), end_base],
                               cwd=root).returncode,
                0, f"{item_id} 文字校正須為再審基線的祖先",
            )
            current = old
        testcase.assertTrue(visited, f"{item_id} 須有實際文字校正紀錄")
        return
    testcase.assertEqual(len(starts), 1, f"{item_id} 起始實質再審紀錄須唯一")
    start_record, end_record = starts[0], ends[0]
    testcase.assertLess(
        item_rechecks.index(start_record), item_rechecks.index(end_record),
        f"{item_id} 實質再審紀錄順序錯誤",
    )

    # The next review's immutable base must contain the starting review but no
    # intervening substantive review for this item.
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    revision_index = audit._history_register_revision_index(root, head)
    start_revision = revision_index.get(
        audit._register_record_signature("substantive_rechecks", start_record)
    )
    testcase.assertIsNotNone(start_revision, f"{item_id} 起始再審必須有已提交快照")
    start_edges = [
        record for _old, _new, record in _historical_recheck_edges(root, item_id)
        if record == start_record
    ]
    testcase.assertEqual(len(start_edges), 1, f"{item_id} 起始再審快照須有效")
    end_base = git_history.rewritten_revision(end_record.get("prior_revision", ""))
    testcase.assertRegex(end_base, r"^[0-9a-f]{40}$", item_id)
    testcase.assertEqual(
        subprocess.run(["git", "merge-base", "--is-ancestor", start_revision, end_base], cwd=root).returncode,
        0,
        f"{item_id} 結束再審基線須延續起始再審",
    )
    start_register = audit._git_json(root, start_revision, register_path)
    end_register = audit._git_json(root, end_base, register_path)
    start_item_rechecks = [
        row for row in start_register.get("substantive_rechecks", [])
        if row.get("id") == item_id
    ]
    end_item_rechecks = [
        row for row in end_register.get("substantive_rechecks", [])
        if row.get("id") == item_id
    ]
    testcase.assertEqual(end_item_rechecks, start_item_rechecks, f"{item_id} 不可略過中間實質再審")
    start_cleanups = start_register.get("reader_copy_cleanups", [])
    end_cleanups = end_register.get("reader_copy_cleanups", [])
    testcase.assertEqual(
        end_cleanups[:len(start_cleanups)], start_cleanups,
        f"{item_id} 讀者文字校正登錄必須追加且不可改寫",
    )

    validated_edges = {}
    for old_item, new_item, record in _historical_reader_copy_edges(root, item_id):
        signature = json.dumps(record, ensure_ascii=False, sort_keys=True)
        validated_edges.setdefault(signature, []).append((old_item, new_item))

    current_sha = start_sha
    interval_records = [
        row for row in end_cleanups[len(start_cleanups):]
        if row.get("id") == item_id
    ]
    for record in interval_records:
        signature = json.dumps(record, ensure_ascii=False, sort_keys=True)
        matches = validated_edges.get(signature, [])
        testcase.assertEqual(len(matches), 1, f"{item_id} 中間文字校正須有唯一已提交快照")
        old_item, new_item = matches[0]
        before_sha = hashlib.sha256(old_item["body"].encode("utf-8")).hexdigest()
        after_sha = hashlib.sha256(new_item["body"].encode("utf-8")).hexdigest()
        testcase.assertEqual(before_sha, current_sha, f"{item_id} 文字校正須依登錄順序銜接")
        current_sha = after_sha
    testcase.assertEqual(
        current_sha, end_sha,
        f"{item_id} 起始與結束審閱間須由有序且已驗證的讀者文字校正完整銜接",
    )


def _assert_copy_sha_sequence(testcase, item_id, edges, start_sha, end_sha):
    """Validate a supplied reader-copy sequence without graph/path search."""
    current_sha = start_sha
    for before_sha, after_sha in edges:
        testcase.assertEqual(before_sha, current_sha, f"{item_id} 文字校正順序或鏈結錯誤")
        current_sha = after_sha
    testcase.assertEqual(current_sha, end_sha, f"{item_id} 文字校正鏈不完整")


def _validated_recheck_edge(testcase, item_id, record, *, root=ROOT):
    """Validate a committed recheck or the exact uncommitted worktree suffix."""
    committed = [
        (old_item, new_item)
        for old_item, new_item, historical in _historical_recheck_edges(root, item_id)
        if historical == record
    ]
    if committed:
        testcase.assertEqual(len(committed), 1, f"{item_id} 實質再審歷史快照須唯一")
        assert_historical_recheck_record(testcase, item_id, record, root=root)
        return committed[0]

    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    testcase.assertEqual(record.get("prior_revision"), head, f"{item_id} 未提交再審只能接在目前 HEAD")
    register_path = "localization/retroactive-review-register-20261019.json"
    base_register = audit._git_json(root, head, register_path)
    current_register = audit.load(root, register_path)
    for field in ("substantive_rechecks", "reader_copy_cleanups"):
        baseline = base_register.get(field, [])
        current = current_register.get(field, [])
        testcase.assertEqual(current[:len(baseline)], baseline, f"{item_id} {field} 必須追加而不可改寫")
    prior_runtime = audit._git_json(root, head, "localization/tw-edition/runtime.json")
    current_runtime = audit.load(root, "localization/tw-edition/runtime.json")
    prior_item = next(row for row in prior_runtime["items"] if row["id"] == item_id)
    current_item = next(row for row in current_runtime["items"] if row["id"] == item_id)
    reviewed_item = audit._substantive_recheck_item(root, record, current_item)
    testcase.assertTrue(
        audit._historical_edge_is_valid(
            root, "WORKTREE", record, prior_item, current_item, reviewed_item
        ),
        f"{item_id} 尚未提交再審必須符合完整工作樹契約",
    )
    return prior_item, reviewed_item


def assert_recheck_history_reaches_current(testcase, item_id, start_record, current_sha, *, root=ROOT):
    """Walk every append-only substantive recheck after a selected record to current body."""
    register = audit.load(root, "localization/retroactive-review-register-20261019.json")
    rows = [row for row in register.get("substantive_rechecks", []) if row.get("id") == item_id]
    start_matches = [index for index, row in enumerate(rows) if row == start_record]
    testcase.assertEqual(len(start_matches), 1, f"{item_id} 指定再審紀錄須唯一")
    selected = rows[start_matches[0]:]
    current = start_record["after_sha256"]
    _validated_recheck_edge(testcase, item_id, start_record, root=root)
    for following in selected[1:]:
        assert_reviewed_body_chain(
            testcase, item_id, current, following["before_sha256"], root=root
        )
        _validated_recheck_edge(testcase, item_id, following, root=root)
        current = following["after_sha256"]
    assert_body_version_matches_review_or_cleanup(testcase, item_id, current, current_sha)


def assert_historical_recheck_record(testcase, item_id, record, *, root=ROOT):
    """Validate a recheck against its immutable commit snapshot, even after later reviews."""
    matches = [
        (old_item, reviewed_item)
        for old_item, reviewed_item, historical_record in _historical_recheck_edges(root, item_id)
        if historical_record == record
    ]
    testcase.assertEqual(len(matches), 1, f"{item_id} 歷史再審快照須唯一且有效")
    old_item, reviewed_item = matches[0]
    testcase.assertEqual(
        hashlib.sha256(old_item["body"].encode("utf-8")).hexdigest(),
        record["before_sha256"],
        item_id,
    )
    testcase.assertEqual(
        hashlib.sha256(reviewed_item["body"].encode("utf-8")).hexdigest(),
        record["after_sha256"],
        item_id,
    )
    if record.get("review_sha256"):
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        revision = audit._history_register_revision_index(root, head).get(
            audit._register_record_signature("substantive_rechecks", record)
        )
        testcase.assertIsNotNone(revision, f"{item_id} 審閱檔版本須可追溯")
        review_path = f"localization/reviews/{item_id}.json"
        review_bytes = subprocess.check_output(
            ["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{review_path}")], cwd=root
        )
        testcase.assertEqual(hashlib.sha256(review_bytes).hexdigest(), record["review_sha256"], item_id)
    return old_item, reviewed_item


def assert_tracked_formal_items_follow_append_only_rechecks(
    testcase, baseline_rows, current_rows, appended_rechecks
):
    """Allow tracked summaries to follow rechecks without losing older entries.

    The tracked list is ID-ordered, so a newly tracked item can be inserted in
    order. Existing IDs must retain their relative order; every newly tracked
    ID must be backed by an appended recheck. A new row records the prior
    review date and source set, while an updated existing row points to the
    latest recheck summary.
    """
    baseline_ids = [row["id"] for row in baseline_rows]
    current_ids = [row["id"] for row in current_rows]
    testcase.assertEqual(len(baseline_ids), len(set(baseline_ids)))
    testcase.assertEqual(len(current_ids), len(set(current_ids)))
    testcase.assertEqual(current_ids, sorted(current_ids), "追蹤條目須依固定 ID 排序")
    baseline_id_set = set(baseline_ids)
    current_id_set = set(current_ids)
    testcase.assertEqual(
        [item_id for item_id in current_ids if item_id in baseline_id_set],
        baseline_ids,
        "既有追蹤條目須保留原順序",
    )

    baseline_by_id = {row["id"]: row for row in baseline_rows}
    current_by_id = {row["id"]: row for row in current_rows}
    appended_by_id = {}
    for record in appended_rechecks:
        appended_by_id.setdefault(record["id"], []).append(record)

    added_ids = current_id_set - baseline_id_set
    testcase.assertTrue(
        added_ids <= set(appended_by_id),
        f"新增追蹤條目必須有追加的實質再審紀錄：{sorted(added_ids - set(appended_by_id))}",
    )
    for item_id in added_ids:
        records = appended_by_id[item_id]
        testcase.assertTrue(records, f"{item_id} 新增追蹤條目必須有實質再審紀錄")
        latest = records[-1]
        current = current_by_id[item_id]
        testcase.assertEqual(current.get("prior_reviewer_date"), latest.get("prior_reviewed_at"), item_id)
        testcase.assertEqual(current.get("prior_source_ids"), latest.get("previous_source_ids"), item_id)
        testcase.assertEqual(
            current.get("new_standard_substantive_review"), latest.get("status"), item_id
        )

    changed_ids = {
        item_id for item_id in baseline_ids
        if baseline_by_id[item_id] != current_by_id[item_id]
    }
    recheck_summary_fields = {
        "prior_reviewer_date",
        "prior_source_ids",
        "new_standard_substantive_review",
        "frequency_applicability",
        "official_statistics_and_denominators",
    }
    for item_id in changed_ids:
        records = appended_by_id.get(item_id, [])
        testcase.assertTrue(records, f"{item_id} 追蹤摘要變更沒有追加再審紀錄")
        latest = records[-1]
        baseline = baseline_by_id[item_id]
        current = current_by_id[item_id]
        changed_fields = {
            field for field in set(baseline) | set(current)
            if baseline.get(field) != current.get(field)
        }
        testcase.assertTrue(
            changed_fields <= recheck_summary_fields,
            f"{item_id} 追蹤摘要含未授權欄位變更：{sorted(changed_fields - recheck_summary_fields)}",
        )
        expected_date = latest.get("reviewed_at", baseline.get("prior_reviewer_date"))
        expected_sources = latest.get("source_ids", baseline.get("prior_source_ids", []))
        expected_status = latest.get(
            "status", baseline.get("new_standard_substantive_review")
        )
        testcase.assertEqual(current.get("prior_reviewer_date"), expected_date, item_id)
        testcase.assertEqual(current.get("prior_source_ids", []), expected_sources, item_id)
        if expected_status is not None:
            testcase.assertEqual(current.get("new_standard_substantive_review"), expected_status, item_id)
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
            assert_reviewed_body_chain(
                testcase, item_id, previous["after_sha256"], following["before_sha256"]
            )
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
    raw = subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=root)
    return json.loads(raw)


def _blob_at(root, revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=root)


def assert_historical_recheck_edge(testcase, root, record, *, merged_revision):
    """驗證歷史批次的前後正文、原審閱、來源及批次審閱快照。"""
    key = record["id"]
    register = _json_at(root, merged_revision, "localization/retroactive-review-register-20261019.json")
    matching_records = [row for row in register.get("substantive_rechecks", []) if row == record]
    testcase.assertEqual(len(matching_records), 1, f"{key} 歷史提交須包含唯一且相同的再審紀錄")
    old_runtime = _json_at(root, record["prior_revision"], "localization/tw-edition/runtime.json")
    new_runtime = _json_at(root, merged_revision, "localization/tw-edition/runtime.json")
    old_item = next(item for item in old_runtime["items"] if item["id"] == key)
    new_item = next(item for item in new_runtime["items"] if item["id"] == key)
    testcase.assertTrue(
        audit._historical_edge_is_valid(root, merged_revision, record, old_item, new_item),
        f"{key} 歷史提交須完整符合正文、來源、manifest、runtime 及審閱快照契約",
    )
    historical_old, historical_reviewed = assert_historical_recheck_record(
        testcase, key, record, root=root
    )
    testcase.assertEqual(historical_old, old_item, key)
    testcase.assertEqual(historical_reviewed, new_item, key)
