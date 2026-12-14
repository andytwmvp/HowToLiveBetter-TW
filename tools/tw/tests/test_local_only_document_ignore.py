"""本機維護文件的忽略規則不得涵蓋讀者文件、政策或查核證據。"""
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
LOCAL_ONLY_PATHS = (
    "AGENTS.md",
    "PROJECT_STATE.md",
    "CLAUDE.md",
    "localization/zh-TW-style-guide.md",
    "localization/audit-fixes.md",
    "localization/ch14-localization.md",
    "localization/ch15-validation.md",
    "localization/ch16-completion-20261017.md",
    "localization/ch19-completion-validation.md",
    "localization/ch19-completion.md",
    "localization/ch19-localization.md",
    "localization/ci-repair-notes.md",
    "localization/content-contract-audit.md",
    "localization/link-audit.md",
    "localization/link-validation.md",
    "localization/traditionalization-report.json",
)
PRESERVED_PATHS = (
    "ATTRIBUTION.md",
    "README.md",
    "REPOSITORY_GUIDE.md",
    "SUPPORT.md",
    "locales/zh-TW/README.md",
    "localization/TAIWAN_REUSE_POLICY.md",
    "localization/RETROACTIVE_REVIEW.md",
    "localization/export-integrity.md",
    "localization/manifest.json",
    "localization/tw-edition/runtime.json",
    "localization/reviews/TW-01-001.json",
)


def ignored(path: str) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", "--quiet", "--", path],
        cwd=ROOT,
        check=False,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(f"git check-ignore failed for {path}: {result.returncode}")
    return result.returncode == 0


class LocalOnlyDocumentIgnoreTests(unittest.TestCase):
    def test_internal_maintainer_documents_are_ignored(self):
        for path in LOCAL_ONLY_PATHS:
            with self.subTest(path=path):
                self.assertTrue(ignored(path), f"{path} must be gitignored")

    def test_reader_documents_governance_and_evidence_are_not_ignored(self):
        for path in PRESERVED_PATHS:
            with self.subTest(path=path):
                self.assertFalse(ignored(path), f"{path} must remain trackable")


if __name__ == "__main__":
    unittest.main()
