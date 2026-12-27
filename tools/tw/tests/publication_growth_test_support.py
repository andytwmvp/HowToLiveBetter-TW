"""Shared checks for additive first-publication batches in historical tests."""
import json
import subprocess
from functools import lru_cache
from pathlib import Path


STAGE_PATH = "localization/ch34-medication-safety-20261213.json"
VOLATILE_COVERAGE_FIELDS = {"json_files_checked", "registry_sources"}
@lru_cache(maxsize=8)
def baseline_content_ids(root: Path, baseline: str) -> tuple[frozenset[str], frozenset[str]]:
    """Read the actual baseline inventories to distinguish new copy from new topics."""
    import re
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True)
    paths = git("ls-tree", "-r", "--name-only", baseline, "--",
                "localization/tw-edition/chapters", "locales/zh-TW/book").splitlines()
    structured, markdown = set(), set()
    for path in paths:
        if path.startswith("localization/tw-edition/chapters/") and path.endswith(".json"):
            chapter = json.loads(git("show", f"{baseline}:{path}"))
            structured.update(f"TW-{chapter['chapter']:02}-{row[0]:03}" for row in chapter["entries"])
        elif path.endswith(".md"):
            markdown.update(re.findall(r"<!--\s*TW-ID:\s*(TW-\d{2}-\d{3})\s*-->", git("show", f"{baseline}:{path}")))
    return frozenset(structured), frozenset(markdown)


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
    stage = json.loads((root / STAGE_PATH).read_text(encoding="utf-8"))
    import git_history
    structured, markdown = baseline_content_ids(root, git_history.rewritten_revision(stage["baseline_main_sha"]))
    new_markdown = ids - markdown
    new_topics = ids - (structured | markdown)
    deltas = {
        "core_reviewed_entries": len(ids),
        "publication_completed_entries": len(ids),
        "legacy_markdown_draft_entries": len(new_markdown),
        "unique_draft_entries": len(new_topics),
        "topics_with_any_content": len(new_topics),
        "entries_without_any_draft": -len(new_topics),
        "topics_without_content": -len(new_topics),
        "topics_with_unreviewed_content": -len(ids & (structured | markdown)),
    }
    manifest = json.loads((root / "localization/manifest.json").read_text(encoding="utf-8"))
    professional_pending = False
    if current["publication_completed_entries"] == len(manifest["entries"]):
        for entry in manifest["entries"]:
            review = json.loads((root / f"localization/reviews/{entry['id']}.json").read_text(encoding="utf-8"))
            professional = review.get("professional_review")
            if not isinstance(professional, dict) or professional.get("obtained") is not True or professional.get("status") != "approved":
                professional_pending = True
                break
    for field in set(current) | set(baseline):
        if field in VOLATILE_COVERAGE_FIELDS:
            continue
        if field == "publication_blockers":
            expected = [
                blocker
                for blocker in baseline[field]
                if blocker.split(":", 1)[0] not in ids
            ]
            if professional_pending and "全書：獨立專業審閱尚未完成" not in expected:
                expected.append("全書：獨立專業審閱尚未完成")
        elif field == "publication_ready" and professional_pending:
            expected = False
        elif field in deltas:
            expected = baseline[field] + deltas[field]
        else:
            expected = baseline.get(field)
        testcase.assertEqual(current.get(field), expected, field)
