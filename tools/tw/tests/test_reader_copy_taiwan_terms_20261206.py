"""Verify Taiwan-specific terminology fixes in reader navigation and self-check copy."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
import retroactive_audit as audit


ROOT = Path(__file__).resolve().parents[3]
BASE_REVISION = "2367248f97751b6641664e96a449a22d9cb570ed"
ITEM_ID = "TW-19-019"
OLD_QUESTION = "我已瞭解「換工作或搬縣市先接續健保與提繳，不付跨省年資轉移費」的做法與適用限制。"
NEW_QUESTION = "我已瞭解「換工作時分開核對勞保、就保、健保與勞退」的做法與適用限制。"
NAVIGATION_EDITS = {
    "locales/zh-TW/book/ch13/README.md": [
        (
            "成人或一歲以上孩子嚴重哽塞，立即119並依臺灣消防急救法處置",
            "成人與一歲以上兒童嚴重哽塞，先打119並交替拍背、腹部推擠",
        ),
        (
            "熱衰竭清醒且能吞嚥才少量補水，重症優先降溫與119",
            "高溫不適先移到陰涼處；意識改變立即降溫並撥119",
        ),
        (
            "一歲以下嬰兒嚴重哽塞，五次拍背與五次胸部衝擊並撥119",
            "未滿一歲嬰兒嚴重哽塞：五次拍背、五次胸部推擠，立刻打119",
        ),
    ],
    "locales/zh-TW/book/ch19/README.md": [
        (
            "換工作或搬縣市先接續健保與提繳，不付跨省年資轉移費",
            "換工作時分開核對勞保、就保、健保與勞退",
        ),
    ],
}


def load_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


class ReaderCopyTaiwanTerms20261206Tests(unittest.TestCase):
    def test_reader_question_cleanup_is_exact_and_preserves_review(self):
        base_runtime = json.loads(git_bytes(BASE_REVISION, "localization/tw-edition/runtime.json"))
        base_items = {item["id"]: item for item in base_runtime["items"]}
        runtime = load_json("localization/tw-edition/runtime.json")
        items = {item["id"]: item for item in runtime["items"]}
        before = base_items[ITEM_ID]
        current = items[ITEM_ID]
        review_revision = None

        base_register = json.loads(git_bytes(
            BASE_REVISION, "localization/retroactive-review-register-20261019.json"
        ))
        current_register = load_json("localization/retroactive-review-register-20261019.json")
        base_rows = base_register["reader_copy_cleanups"]
        current_rows = current_register["reader_copy_cleanups"]
        rows = [
            row for row in current_rows
            if git_history.rewritten_revision(row.get("prior_revision")) == BASE_REVISION
            and row.get("transform") == "reader_copy_cleanup_v6"
        ]
        self.assertEqual([row["id"] for row in rows], [ITEM_ID])
        self.assertEqual(current_rows[:len(base_rows)], base_rows)
        self.assertEqual(current_rows[len(base_rows):len(base_rows) + len(rows)], rows)

        record = rows[0]
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        review_revision = audit._history_register_revision_index(ROOT, head)[
            audit._register_record_signature("reader_copy_cleanups", record)
        ]
        snapshot = json.loads(git_bytes(review_revision, "localization/tw-edition/runtime.json"))
        current = next(item for item in snapshot["items"] if item["id"] == ITEM_ID)
        audit.assert_preserved_or_rechecked(self, current, items[ITEM_ID])
        self.assertEqual(record["edits"], [{
            "field": "question",
            "from": OLD_QUESTION,
            "to": NEW_QUESTION,
            "occurrences": 1,
        }])
        self.assertTrue(audit.documented_reader_item_cleanup(before, current, record))
        audit.validate_reader_copy_cleanup_history(ROOT, record, current, snapshot_revision=review_revision)
        self.assertEqual(current["question"], NEW_QUESTION)
        self.assertEqual(current["title"], before["title"])
        self.assertEqual(current["body"], before["body"])
        self.assertEqual(current["source_ids"], before["source_ids"])
        self.assertEqual(
            git_bytes(review_revision, current["target_path"]).decode("utf-8"), current["body"]
        )
        self.assertNotIn("跨省", current["question"])

        prior_review_bytes = git_bytes(BASE_REVISION, f"localization/reviews/{ITEM_ID}.json")
        prior_review = json.loads(prior_review_bytes)
        review = (json.loads(git_bytes(review_revision, f"localization/reviews/{ITEM_ID}.json"))
                  if review_revision else load_json(f"localization/reviews/{ITEM_ID}.json"))
        digest = sha256(current["body"].encode("utf-8"))
        self.assertEqual(record["before_sha256"], digest)
        self.assertEqual(record["after_sha256"], digest)
        self.assertEqual(record["prior_review_sha256"], sha256(prior_review_bytes))
        self.assertEqual(review["target_sha256"], digest)
        self.assertEqual(review["source_reviewed_sha256"], digest)
        expected_review = dict(prior_review)
        expected_review["source_reviewed_sha256"] = digest
        expected_review["reader_copy_cleanup"] = {
            "transform": "reader_copy_cleanup_v6",
            "before_sha256": digest,
            "after_sha256": digest,
            "before_reader_sha256": record["before_reader_sha256"],
            "after_reader_sha256": record["after_reader_sha256"],
        }
        self.assertEqual(review, expected_review)

    def test_navigation_uses_taiwan_guidance_terms_not_false_law_or_province_terms(self):
        runtime = load_json("localization/tw-edition/runtime.json")
        items = {item["id"]: item for item in runtime["items"]}
        for path, edits in NAVIGATION_EDITS.items():
            before = git_bytes(BASE_REVISION, path).decode("utf-8")
            expected = before
            for old, new in edits:
                self.assertEqual(expected.count(old), 1)
                expected = expected.replace(old, new, 1)
            actual = (ROOT / path).read_text(encoding="utf-8")
            self.assertEqual(actual, expected)
            for old, new in edits:
                self.assertIn(new, actual)
                self.assertNotIn(old, actual)

        self.assertEqual(
            items["TW-13-026"]["title"],
            "成人與一歲以上兒童嚴重哽塞，先打119並交替拍背、腹部推擠",
        )
        self.assertEqual(items[ITEM_ID]["title"], NAVIGATION_EDITS[
            "locales/zh-TW/book/ch19/README.md"
        ][0][1])
        self.assertNotIn("跨省", items[ITEM_ID]["question"])
        self.assertNotIn("臺灣消防急救法", (ROOT / "locales/zh-TW/book/ch13/README.md").read_text(
            encoding="utf-8"
        ))


if __name__ == "__main__":
    unittest.main()
