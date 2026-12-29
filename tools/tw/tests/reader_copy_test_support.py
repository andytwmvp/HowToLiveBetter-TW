"""Helpers for keeping substantive reviews distinct from later copy edits."""
import hashlib
from functools import lru_cache

from content_validation import load_json
import retroactive_audit as audit
from retroactive_audit import ROOT, normalize_reader_item, validate_reader_copy_cleanup_history


def assert_professional_review_pending(testcase, reviewer: str) -> None:
    """Accept equivalent provenance wording while preserving the review boundary."""
    testcase.assertIn("AI", reviewer)
    testcase.assertTrue("專業" in reviewer)
    testcase.assertTrue(any(phrase in reviewer for phrase in ("非獨立", "未取得獨立", "尚待獨立專業審閱")))


@lru_cache(maxsize=1)
def _current_reader_state():
    runtime = load_json(ROOT / "localization/tw-edition/runtime.json")
    register = load_json(ROOT / "localization/retroactive-review-register-20261019.json")
    return (
        {item["id"]: item for item in runtime["items"]},
        register.get("reader_copy_cleanups", []),
    )


@lru_cache(maxsize=512)
def _validated_cleanup_prior_item(item_id: str, current_sha256: str) -> dict:
    items, cleanups = _current_reader_state()
    item = items[item_id]
    matches = [
        row for row in cleanups
        if row.get("id") == item_id and row.get("after_sha256") == current_sha256
    ]
    if len(matches) != 1:
        raise AssertionError(
            f"{item_id} 的讀者正文整理紀錄應恰有一筆，實際為 {len(matches)} 筆"
        )
    previous = validate_reader_copy_cleanup_history(ROOT, matches[0], item)
    return previous


def _validated_cleanup_prior(item_id: str, current_sha256: str) -> str:
    return _validated_cleanup_prior_item(item_id, current_sha256)["body"]


def assert_body_version_matches_review_or_cleanup(
    testcase,
    item_id: str,
    substantive_sha256: str,
    observed_sha256: str,
) -> None:
    """Check current text against a reviewed version and its recorded history chain."""
    items, _cleanups = _current_reader_state()
    item = items[item_id]
    actual_sha256 = hashlib.sha256(item["body"].encode("utf-8")).hexdigest()
    testcase.assertEqual(actual_sha256, observed_sha256, f"{item_id} runtime body hash")
    if actual_sha256 == substantive_sha256:
        return
    register = load_json(ROOT / "localization/retroactive-review-register-20261019.json")
    has_substantive_record = any(
        record.get("id") == item_id and record.get("after_sha256") == substantive_sha256
        for record in register.get("substantive_rechecks", [])
    )
    if has_substantive_record:
        reviewed = [
            new for _old, new, record in audit._historical_recheck_edges(ROOT, item_id)
            if record.get("after_sha256") == substantive_sha256
        ]
        if len(reviewed) != 1:
            raise AssertionError(f"{item_id} 的歷史實質審閱版本不唯一")
        # A later substantive re-review may follow one or more copy-only edits.
        # Validate the full registered history graph instead of requiring today's
        # body to remain at the older review's exact SHA.
        audit.assert_preserved_or_rechecked(testcase, reviewed[0], item)
        return

    # First publications can have no substantive-recheck row. Their reader-copy
    # cleanup history still has to lead back to the exact reviewed body.
    current_reader_sha256 = audit._reader_fields_sha256(item)
    rows = [
        row for row in _current_reader_state()[1]
        if row.get("id") == item_id
        and row.get("after_sha256") == actual_sha256
        and row.get("after_reader_sha256", current_reader_sha256) == current_reader_sha256
    ]
    if len(rows) != 1:
        raise AssertionError(f"{item_id} 的讀者正文整理版本不唯一")
    reviewed_item = audit._pre_cleanup_reviewed_item(
        ROOT, item, rows[0], target_sha256=substantive_sha256
    )
    prior_sha256 = hashlib.sha256(reviewed_item["body"].encode("utf-8")).hexdigest()
    testcase.assertEqual(
        prior_sha256,
        substantive_sha256,
        f"{item_id} copy cleanup chain must reach the substantively reviewed body",
    )
    audit.assert_preserved_or_rechecked(testcase, reviewed_item, item)


def assert_reader_limits_match_review_or_cleanup(testcase, item_id: str, reviewed_limit: str) -> None:
    """Allow reader-facing limits to be normalized while requiring an exact history edge."""
    items, _cleanups = _current_reader_state()
    item = items[item_id]
    if item["limits"] == reviewed_limit:
        return
    current_sha256 = hashlib.sha256(item["body"].encode("utf-8")).hexdigest()
    previous = _validated_cleanup_prior_item(item_id, current_sha256)
    normalized, _removed = normalize_reader_item(previous)
    testcase.assertEqual(item["limits"], normalized["limits"], f"{item_id} reader limits")


def assert_substantive_snapshot(testcase, item_id: str, reviewed_at: str, evidence: dict) -> dict:
    """Verify a dated historical review through its committed evidence chain."""
    items, _ = _current_reader_state()
    edges = [
        (reviewed, record)
        for _old, reviewed, record in audit._historical_recheck_edges(ROOT, item_id)
        if record.get("reviewed_at") == reviewed_at
        and record.get("after_sha256") == evidence["after_sha256"]
    ]
    testcase.assertEqual(len(edges), 1, item_id)
    reviewed, record = edges[0]
    testcase.assertEqual(record["source_ids"], evidence["source_ids"])
    testcase.assertEqual(record["before_sha256"], evidence["before_sha256"])
    testcase.assertEqual(hashlib.sha256(reviewed["body"].encode()).hexdigest(), evidence["after_sha256"])
    testcase.assertEqual(record["status"], "ai_source_rechecked_professional_pending")
    audit.assert_preserved_or_rechecked(testcase, reviewed, items[item_id])
    return record


def historical_review_snapshot(testcase, item_id: str, reviewed_at: str, evidence: dict) -> dict:
    """Read the exact committed review, with its matching manifest and reader row."""
    import json
    import subprocess
    items, _ = _current_reader_state()
    edges = [(reviewed, record)
             for _old, reviewed, record in audit._historical_recheck_edges(ROOT, item_id)
             if record.get("reviewed_at") == reviewed_at
             and record.get("after_sha256") == evidence["after_sha256"]]
    testcase.assertEqual(len(edges), 1, item_id)
    reviewed, record = edges[0]
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    revision = audit._history_register_revision_index(ROOT, head)[
        audit._register_record_signature("substantive_rechecks", record)]
    def at_revision(path):
        return json.loads(subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=ROOT))
    review = at_revision(f"localization/reviews/{item_id}.json")
    manifest = next(e for e in at_revision("localization/manifest.json")["entries"] if e["id"] == item_id)
    testcase.assertEqual(review["target_sha256"], evidence["after_sha256"])
    testcase.assertEqual(reviewed["source_ids"], evidence["source_ids"])
    testcase.assertEqual(record["before_sha256"], evidence["before_sha256"])
    audit.assert_preserved_or_rechecked(testcase, reviewed, items[item_id])
    return {"item": reviewed, "review": review, "manifest": manifest, "record": record}


def prior_review_snapshot(testcase, item_id: str, rechecked_at: str) -> dict:
    """Read the exact previously published review before a subsequent recheck."""
    import json
    import subprocess
    import git_history

    items, _ = _current_reader_state()
    register = load_json(ROOT / "localization/retroactive-review-register-20261019.json")
    rows = [r for r in register["substantive_rechecks"]
            if r["id"] == item_id and r["reviewed_at"] == rechecked_at]
    testcase.assertEqual(len(rows), 1, item_id)
    row = rows[0]
    revision = row["prior_revision"]

    def raw(path):
        return subprocess.check_output(
            ["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT
        )

    runtime = json.loads(raw("localization/tw-edition/runtime.json"))
    item = next(i for i in runtime["items"] if i["id"] == item_id)
    review_bytes = raw(f"localization/reviews/{item_id}.json")
    review = json.loads(review_bytes)
    manifest = next(e for e in json.loads(raw("localization/manifest.json"))["entries"]
                    if e["id"] == item_id)
    testcase.assertEqual(hashlib.sha256(review_bytes).hexdigest(), row["prior_review_sha256"])
    testcase.assertEqual(hashlib.sha256(item["body"].encode()).hexdigest(), row["before_sha256"])
    testcase.assertEqual(review["target_sha256"], row["before_sha256"])
    testcase.assertEqual(raw(item["target_path"]).decode(), item["body"])
    audit.assert_preserved_or_rechecked(testcase, item, items[item_id])
    return {"item": item, "review": review, "manifest": manifest, "record": row}


def snapshot_before_later_review(testcase, item_id: str, reviewed_at: str) -> dict:
    """Read the exact committed substantive review, checking its path to today."""
    import json
    import subprocess

    items, _ = _current_reader_state()
    edges = [(item, record) for _old, item, record
             in audit._historical_recheck_edges(ROOT, item_id)
             if record["reviewed_at"] == reviewed_at]
    testcase.assertEqual(len(edges), 1, item_id)
    item, record = edges[0]
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    revision = audit._history_register_revision_index(ROOT, head)[
        audit._register_record_signature("substantive_rechecks", record)]

    def at(path):
        return subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=ROOT)

    review_bytes = at(f"localization/reviews/{item_id}.json")
    review = json.loads(review_bytes)
    if record.get("review_sha256"):
        testcase.assertEqual(hashlib.sha256(review_bytes).hexdigest(), record["review_sha256"])
    testcase.assertEqual(review["source_checks"], record["source_checks"])
    testcase.assertEqual(hashlib.sha256(item["body"].encode()).hexdigest(), record["after_sha256"])
    testcase.assertEqual(review["target_sha256"], record["after_sha256"])
    manifest = next((e for e in json.loads(at("localization/manifest.json"))["entries"]
                     if e["id"] == item_id), None)
    audit.assert_preserved_or_rechecked(testcase, item, items[item_id])
    return {"item": item, "review": review, "manifest": manifest, "record": record}
