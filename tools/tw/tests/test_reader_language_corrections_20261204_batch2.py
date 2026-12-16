"""Validate the second 2026-12-04 reader-language correction batch."""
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
SNAPSHOT_REVISION = "355f2425ef139c092d012cdd2976a3f4e9fac8b3"
BASE_REVISION = "50140778453dbf0ca694d8d540a1a7abc9ac0561"

EXPECTED_EDITS = {
    "TW-01-048": [
        ("title", "木耳復水與米麵濕製品要冷藏控時，煮沸不能挽救已形成的邦克列酸",
         "木耳泡發及米麵濕製品都應冷藏並注意保存時間；煮沸不能挽救已形成的邦克列酸", 1),
        ("body", "# 木耳復水與米麵濕製品要冷藏控時，煮沸不能挽救已形成的邦克列酸",
         "# 木耳泡發及米麵濕製品都應冷藏並注意保存時間；煮沸不能挽救已形成的邦克列酸", 1),
    ],
    "TW-02-008": [
        ("title", "檳榔不因加料而安全：停止嚼檳並安排口腔檢查",
         "檳榔不因加料而安全：停止嚼檳榔並安排口腔檢查", 1),
        ("body", "# 檳榔不因加料而安全：停止嚼檳並安排口腔檢查",
         "# 檳榔不因加料而安全：停止嚼檳榔並安排口腔檢查", 1),
    ],
    "TW-02-013": [
        ("title", "睡眠長短看需要與白天狀態：打鼾憋氣或嗜睡要求助",
         "睡眠時間依個人需要與白天狀況調整；睡眠中反覆憋氣或打鼾伴白天嗜睡，應就醫評估", 1),
        ("body", "# 睡眠長短看需要與白天狀態：打鼾憋氣或嗜睡要求助",
         "# 睡眠時間依個人需要與白天狀況調整；睡眠中反覆憋氣或打鼾伴白天嗜睡，應就醫評估", 1),
    ],
    "TW-02-042": [
        ("title", "烹調時使用抽油煙機，依室外空氣與廚房格局換氣",
         "烹調時使用抽油煙機；開窗換氣須考量室外空氣與住家條件", 1),
        ("body", "# 烹調時使用抽油煙機，依室外空氣與廚房格局換氣",
         "# 烹調時使用抽油煙機；開窗換氣須考量室外空氣與住家條件", 1),
    ],
    "TW-02-044": [
        ("title", "本來就想養狗，再把符合強度的遛狗算進活動量；別為了長壽才養",
         "本來就想養狗，再把達到中等強度的遛狗時間計入活動量；別為了長壽才養", 1),
        ("body", "# 本來就想養狗，再把符合強度的遛狗算進活動量；別為了長壽才養",
         "# 本來就想養狗，再把達到中等強度的遛狗時間計入活動量；別為了長壽才養", 1),
    ],
    "TW-25-010": [
        ("body", "平臺", "平台", 2),
    ],
    "TW-26-005": [
        ("title", "平臺先確認賣家與責任，交易紀錄按實際法規保存",
         "平台先確認賣家與責任，交易紀錄按實際法規保存", 1),
        ("limits", "平臺自稱不負責", "平台自稱不負責", 1),
    ],
}


def load_json(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def sha256(value):
    return hashlib.sha256(value).hexdigest()


class ReaderLanguageCorrectionsBatch2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = load_json("localization/tw-edition/runtime.json")
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.snapshot_items = {item["id"]: item for item in json.loads(git_bytes(
            SNAPSHOT_REVISION, "localization/tw-edition/runtime.json"
        ))["items"]}
        cls.base_runtime = json.loads(git_bytes(BASE_REVISION, "localization/tw-edition/runtime.json"))
        cls.base_items = {item["id"]: item for item in cls.base_runtime["items"]}
        cls.register = load_json("localization/retroactive-review-register-20261019.json")
        cls.records = [
            row for row in cls.register["reader_copy_cleanups"]
            if git_history.rewritten_revision(row.get("prior_revision")) == BASE_REVISION
            and row.get("transform") == "reader_copy_cleanup_v6"
        ]

    def test_exact_reader_edits_replay_from_base_and_preserve_sources(self):
        records = {row["id"]: row for row in self.records}
        self.assertEqual(set(records), set(EXPECTED_EDITS))
        self.assertEqual(len(records), len(EXPECTED_EDITS))
        for item_id, expected in EXPECTED_EDITS.items():
            with self.subTest(item_id=item_id):
                record = records[item_id]
                self.assertEqual(
                    record["edits"],
                    [
                        {"field": field, "from": old, "to": new, "occurrences": count}
                        for field, old, new, count in expected
                    ],
                )
                before = self.base_items[item_id]
                current = self.snapshot_items[item_id]
                self.assertTrue(audit.documented_reader_item_cleanup(before, current, record))
                audit.validate_reader_copy_cleanup_history(ROOT, record, current, snapshot_revision=SNAPSHOT_REVISION)
                self.assertEqual(before["source_ids"], current["source_ids"])
                self.assertEqual(
                    git_bytes(SNAPSHOT_REVISION, current["target_path"]).decode(),
                    current["body"],
                )
                body_digest = sha256(current["body"].encode("utf-8"))
                review = json.loads(git_bytes(SNAPSHOT_REVISION, f"localization/reviews/{item_id}.json"))
                self.assertEqual(record["prior_review_sha256"], sha256(git_bytes(
                    BASE_REVISION, f"localization/reviews/{item_id}.json"
                )))
                self.assertEqual(body_digest, record["after_sha256"])
                self.assertEqual(body_digest, review["target_sha256"])
                self.assertEqual(body_digest, review["reader_copy_cleanup"]["after_sha256"])
                self.assertEqual(
                    review["reader_copy_cleanup"]["after_reader_sha256"],
                    record["after_reader_sha256"],
                )

    def test_cleanup_history_is_append_only_and_ordered(self):
        base = json.loads(git_bytes(
            BASE_REVISION, "localization/retroactive-review-register-20261019.json"
        ))
        old_rows = base["reader_copy_cleanups"]
        new_rows = self.register["reader_copy_cleanups"]
        self.assertEqual(new_rows[:len(old_rows)], old_rows)
        self.assertEqual(
            new_rows[len(old_rows):len(old_rows) + len(self.records)],
            self.records,
        )
        self.assertEqual([row["id"] for row in self.records], sorted(EXPECTED_EDITS))

    def test_titles_match_chapter_navigation_and_article_heading(self):
        for item_id in EXPECTED_EDITS:
            with self.subTest(item_id=item_id):
                item = self.items[item_id]
                article = (ROOT / item["target_path"]).read_text(encoding="utf-8")
                self.assertIn("# " + item["title"], article)
                chapter = int(item_id.split("-")[1])
                readme = (ROOT / f"locales/zh-TW/book/ch{chapter:02d}/README.md").read_text(
                    encoding="utf-8"
                )
                self.assertIn(f"[{item['title']}]({item_id}.md)", readme)

    def test_wording_changes_do_not_change_review_or_publication_status(self):
        manifest = json.loads(git_bytes(SNAPSHOT_REVISION, "localization/manifest.json"))
        base_manifest = json.loads(git_bytes(BASE_REVISION, "localization/manifest.json"))
        entries = {entry["id"]: entry for entry in manifest["entries"]}
        base_entries = {entry["id"]: entry for entry in base_manifest["entries"]}
        for item_id in EXPECTED_EDITS:
            with self.subTest(item_id=item_id):
                self.assertEqual(entries[item_id], base_entries[item_id])
        self.assertEqual(
            self.items["TW-26-005"]["body"],
            self.base_items["TW-26-005"]["body"],
        )
        self.assertNotIn("平臺", self.items["TW-25-010"]["body"])
        self.assertIn("平台自稱不負責", self.items["TW-26-005"]["limits"])
        self.assertFalse(load_json("localization/tw-edition/coverage.json")["publication_ready"])


if __name__ == "__main__":
    unittest.main()
