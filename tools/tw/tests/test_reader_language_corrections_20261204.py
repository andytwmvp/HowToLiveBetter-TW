"""Validate the 2026-12-04 reader-language corrections and their append-only history."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import retroactive_audit as audit


ROOT = Path(__file__).resolve().parents[3]
BASE_REVISION = "6ffc1c56c06e0b91c8e37619e16f759fb75f3292"
ITEM_IDS = (
    "TW-01-001",
    "TW-01-003",
    "TW-01-012",
    "TW-13-034",
    "TW-13-047",
    "TW-25-010",
    "TW-26-001",
    "TW-26-004",
    "TW-34-003",
)


def load_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


class ReaderLanguageCorrections20261204Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = load_json("localization/tw-edition/runtime.json")
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.register = load_json("localization/retroactive-review-register-20261019.json")
        cls.evidence = load_json("localization/reader-surface-language-corrections-20261204.json")

    def test_reader_copy_cleanups_replay_from_the_exact_prior_version(self):
        self.assertEqual(self.evidence["prior_revision"], BASE_REVISION)
        self.assertEqual(self.evidence["reviewed_at"], "2026-12-04")
        base_runtime = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE_REVISION}:localization/tw-edition/runtime.json"],
            cwd=ROOT,
        ))
        base_items = {item["id"]: item for item in base_runtime["items"]}
        for item_id in ITEM_IDS:
            with self.subTest(item_id=item_id):
                records = [
                    row for row in self.register["reader_copy_cleanups"]
                    if row.get("id") == item_id
                    and row.get("prior_revision") == BASE_REVISION
                    and row.get("transform") == "reader_copy_cleanup_v6"
                ]
                self.assertEqual(len(records), 1)
                previous = base_items[item_id]
                current = self.items[item_id]
                self.assertTrue(audit.documented_reader_item_cleanup(previous, current, records[0]))
                audit.validate_reader_copy_cleanup_history(ROOT, records[0], current)

    def test_navigation_edits_match_the_recorded_base_and_current_files(self):
        self.assertEqual(self.evidence["schema_version"], 1)
        surfaces = {row["path"]: row for row in self.evidence["reader_surfaces"]}
        self.assertEqual(
            set(surfaces),
            {
                "locales/zh-TW/book/ch01/README.md",
                "locales/zh-TW/book/ch13/README.md",
                "locales/zh-TW/book/ch21/README.md",
                "locales/zh-TW/book/ch25/README.md",
                "locales/zh-TW/book/ch26/README.md",
                "locales/zh-TW/book/ch34/README.md",
            },
        )
        for path, row in surfaces.items():
            with self.subTest(path=path):
                before = subprocess.check_output(
                    ["git", "show", f"{BASE_REVISION}:{path}"], cwd=ROOT
                )
                after = (ROOT / path).read_bytes()
                self.assertEqual(hashlib.sha256(before).hexdigest(), row["before_sha256"])
                self.assertEqual(hashlib.sha256(after).hexdigest(), row["after_sha256"])
                before_text = before.decode("utf-8")
                expected = before_text
                for edit in row["edits"]:
                    self.assertEqual(edit["occurrences"], before_text.count(edit["from"]))
                    expected = expected.replace(edit["from"], edit["to"], edit["occurrences"])
                self.assertEqual(after.decode("utf-8"), expected)

    def test_high_risk_labels_explain_taiwanese_actions_and_scope(self):
        expected = {
            "TW-01-035": "器官不可買賣；活體腎臟捐贈須自由決定並經核定醫院評估",
            "TW-13-042": "在臺灣遭遇性侵害：先確保安全，再尋求醫療與保護協助",
            "TW-21-004": "境外醫療、後送與旅平險分開核對",
            "TW-25-009": "勞保、國保、勞退、保險金與遺產分開確認資格及期限",
        }
        for item_id, phrase in expected.items():
            with self.subTest(item_id=item_id):
                chapter = item_id.split("-")[1]
                text = (ROOT / f"locales/zh-TW/book/ch{chapter}/README.md").read_text(encoding="utf-8")
                self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
