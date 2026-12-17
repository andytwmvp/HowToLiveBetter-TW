"""Shared checks for additive first-publication batches in historical tests."""
import json
import subprocess
from pathlib import Path


STAGE_PATH = "localization/ch34-medication-safety-20261213.json"
VOLATILE_COVERAGE_FIELDS = {"json_files_checked", "registry_sources"}
COVERAGE_DELTAS_PER_FIRST_PUBLICATION = {
    "core_reviewed_entries": 1,
    "entries_without_any_draft": -1,
    "legacy_markdown_draft_entries": 1,
    "publication_completed_entries": 1,
    "topics_with_any_content": 1,
    "topics_without_content": -1,
    "unique_draft_entries": 1,
}


def first_publication_ids(root: Path) -> set[str]:
    stage = json.loads((root / STAGE_PATH).read_text(encoding="utf-8"))
    # Compare with the stage's pre-publication manifest so later first
    # publications are accounted for without maintaining another ID list.
    import git_history
    baseline = git_history.rewritten_revision(stage["baseline_main_sha"])
    old = json.loads(subprocess.check_output(
        ["git", "show", f"{baseline}:localization/manifest.json"], cwd=root, text=True
    ))
    previous = {row["id"]: row for row in old["entries"]}
    current = json.loads((root / "localization/manifest.json").read_text(encoding="utf-8"))
    additions = set()
    for row in current["entries"]:
        if previous[row["id"]]["status"] != "verified" and row["status"] == "verified":
            if not row.get("target_path") or not row.get("sources"):
                raise AssertionError(f"{row['id']} lacks first-publication evidence")
            additions.add(row["id"])
    return additions


def assert_coverage_matches_first_publications(testcase, current, baseline, root: Path) -> None:
    """Keep old coverage snapshots intact while accounting for this additive batch."""
    ids = first_publication_ids(root)
    for field in set(current) | set(baseline):
        if field in VOLATILE_COVERAGE_FIELDS:
            continue
        if field == "publication_blockers":
            expected = [
                blocker
                for blocker in baseline[field]
                if blocker.split(":", 1)[0] not in ids
            ]
        elif field in COVERAGE_DELTAS_PER_FIRST_PUBLICATION:
            expected = baseline[field] + len(ids) * COVERAGE_DELTAS_PER_FIRST_PUBLICATION[field]
        else:
            expected = baseline.get(field)
        testcase.assertEqual(current.get(field), expected, field)
