"""歷史改寫後仍以原始 SHA 保留審閱證據並讀取等價 Git 快照。"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
from git_history import rewritten_git_object_spec, rewritten_revision


class GitHistoryRewriteTests(unittest.TestCase):
    def test_recorded_revisions_resolve_to_existing_filtered_commits(self):
        mapping = json.loads(
            (ROOT / "tools/tw/git-history-rewrite-map.json").read_text(encoding="utf-8")
        )["original_to_rewritten"]
        self.assertTrue(mapping)
        self.assertEqual(len(mapping), len(set(mapping.values())))
        for original, rewritten in mapping.items():
            with self.subTest(original=original):
                self.assertEqual(rewritten_revision(original), rewritten)
                self.assertEqual(
                    subprocess.run(
                        ["git", "cat-file", "-e", rewritten], cwd=ROOT,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    ).returncode,
                    0,
                )

    def test_object_specs_preserve_paths_and_leave_current_revisions_unchanged(self):
        mapping = json.loads(
            (ROOT / "tools/tw/git-history-rewrite-map.json").read_text(encoding="utf-8")
        )["original_to_rewritten"]
        original, rewritten = next(iter(mapping.items()))
        self.assertEqual(
            rewritten_git_object_spec(f"{original}:localization/manifest.json"),
            f"{rewritten}:localization/manifest.json",
        )
        self.assertEqual(
            rewritten_git_object_spec("HEAD:localization/manifest.json"),
            "HEAD:localization/manifest.json",
        )
        self.assertEqual(rewritten_revision("a" * 40), "a" * 40)


if __name__ == "__main__":
    unittest.main()
