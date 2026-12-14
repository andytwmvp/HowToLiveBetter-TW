"""Pin the 2026-12-07 reader-copy corrections and their append-only history."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
import retroactive_audit as audit
from publication_growth_test_support import first_publication_ids


ROOT = Path(__file__).resolve().parents[3]
BASE_REVISION = "ffd63a2f8ec26e9d51b70366e1e00dcf411bc3dd"
FIRST_PUBLICATION_IDS = first_publication_ids(Path(__file__).resolve().parents[3])

ITEM_EDITS = {
    "TW-01-037": [
        (
            "body",
            "保留吃飯、交通及住居等必要支出。",
            "先保留基本生活所需的飲食、交通與居住支出。",
            1,
        ),
    ],
    "TW-01-043": [
        (
            "body",
            "立即危險協助通報119。非立即危急也可一起撥臺灣安心專線1925，衛福部列為24小時免付費心理諮詢，或陪同精神醫療門診並安排後續聯絡；專線不能取代急救。",
            "若有立即危險，請立即撥119求援；若目前沒有立即危險，可陪對方撥臺灣安心專線1925（衛福部提供24小時免付費心理諮詢），也可陪同至精神醫療門診並安排後續聯絡。1925不能取代119等緊急救援。",
            1,
        ),
    ],
}

SURFACE_EDITS = {
    "locales/zh-TW/book/ch01/README.md": (
        "f6d4664e6fcba08aae734589d965046fc6897cd7fc96d5dc22b46c57ee70269d",
        "278986829911a26dff13240dc5019c90a394a2d8b2f150da5ba04fae9c0716f3",
        [
            (
                "流感疫苗依2026當季資格預約，長者與慢性病患者優先確認",
                "流感疫苗依當季資格安排，長者與慢性病患者先確認",
                1,
            ),
        ],
    ),
    "locales/zh-TW/book/ch07/README.md": (
        "67116e6e07cfb52a8865d7419485d2f64cb3c9bd2ef0055847b089cf0a1bcca2",
        "6516650ac5f2753255169c34dbaba68d74467c5d823124126f31e877ec2aa73d",
        [
            (
                "今晚無處可住時，先說明所在位置與風險，再由所在地縣市政府社會局（處）評估安置",
                "今晚無處可住時，先確保安全並聯絡所在地縣市政府社會局（處）",
                1,
            ),
            (
                "身心障礙支持按需求分項申請，輔具先評估核定再購買",
                "身心障礙支持依需求分項申請，輔具先確認評估與核准流程",
                1,
            ),
            (
                "求職以可調整的紀錄與回饋推進，不以大量投件當成唯一成果",
                "找工作別只顧著投履歷，記下進度再調整方向",
                1,
            ),
        ],
    ),
    "locales/zh-TW/book/ch13/README.md": (
        "d54a756ea6bac62c9ad64d97823ee17132d9ec6cd79e1902735b37e855935a1e",
        "78096543a668d0e96cfb9ec7f223a39aee040188b7c5b162873e0e802d1f4809",
        [
            (
                "熱衰竭清醒且能吞嚥才少量補水，重症優先降溫與119",
                "高溫不適先移到陰涼處；意識改變立即降溫並撥119",
                1,
            ),
            (
                "一歲以下嬰兒嚴重哽塞，五次拍背與五次胸部衝擊並撥119",
                "未滿一歲嬰兒嚴重哽塞：五次拍背、五次胸部推擠，立刻打119",
                1,
            ),
        ],
    ),
}


def load_json(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def sha256(value):
    return hashlib.sha256(value).hexdigest()


class ReaderLanguageCorrections20261207Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = load_json("localization/tw-edition/runtime.json")
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.base_runtime = json.loads(
            git_bytes(BASE_REVISION, "localization/tw-edition/runtime.json")
        )
        cls.base_items = {item["id"]: item for item in cls.base_runtime["items"]}
        cls.register = load_json("localization/retroactive-review-register-20261019.json")
        cls.base_register = json.loads(
            git_bytes(BASE_REVISION, "localization/retroactive-review-register-20261019.json")
        )

    def test_reader_copy_edits_replay_and_preserve_review_evidence(self):
        records = {
            row["id"]: row
            for row in self.register["reader_copy_cleanups"]
            if git_history.rewritten_revision(row.get("prior_revision")) == BASE_REVISION
            and row.get("transform") == "reader_copy_cleanup_v6"
            and row.get("id") in ITEM_EDITS
        }
        self.assertEqual(set(records), set(ITEM_EDITS))
        for item_id, expected_edits in ITEM_EDITS.items():
            with self.subTest(item_id=item_id):
                record = records[item_id]
                self.assertEqual(
                    record["edits"],
                    [
                        {"field": field, "from": old, "to": new, "occurrences": count}
                        for field, old, new, count in expected_edits
                    ],
                )
                previous = self.base_items[item_id]
                current = self.items[item_id]
                self.assertTrue(audit.documented_reader_item_cleanup(previous, current, record))
                audit.validate_reader_copy_cleanup_history(ROOT, record, current)
                self.assertEqual(previous["source_ids"], current["source_ids"])
                self.assertEqual(
                    (ROOT / current["target_path"]).read_text(encoding="utf-8"),
                    current["body"],
                )

                body_sha = sha256(current["body"].encode("utf-8"))
                review_path = f"localization/reviews/{item_id}.json"
                previous_review_raw = git_bytes(BASE_REVISION, review_path)
                previous_review = json.loads(previous_review_raw)
                review = load_json(review_path)
                self.assertEqual(record["prior_review_sha256"], sha256(previous_review_raw))
                expected_review = dict(previous_review)
                expected_review["target_sha256"] = body_sha
                expected_review["source_reviewed_sha256"] = record["before_sha256"]
                expected_review["reader_copy_cleanup"] = {
                    key: record[key]
                    for key in (
                        "transform",
                        "before_sha256",
                        "after_sha256",
                        "before_reader_sha256",
                        "after_reader_sha256",
                    )
                }
                self.assertEqual(review, expected_review)

    def test_cleanup_history_is_append_only(self):
        old_rows = self.base_register["reader_copy_cleanups"]
        new_rows = self.register["reader_copy_cleanups"]
        self.assertEqual(new_rows[: len(old_rows)], old_rows)
        appended = new_rows[len(old_rows) :]
        stage_rows = [row for row in appended if git_history.rewritten_revision(row.get("prior_revision")) == BASE_REVISION]
        self.assertEqual([row["id"] for row in stage_rows], sorted(ITEM_EDITS))
        self.assertTrue(all(git_history.rewritten_revision(row.get("prior_revision")) == BASE_REVISION for row in stage_rows))

    def test_readme_edits_are_exact_and_match_runtime_titles(self):
        title_ids = {
            "TW-01-020": "locales/zh-TW/book/ch01/README.md",
            "TW-07-004": "locales/zh-TW/book/ch07/README.md",
            "TW-07-008": "locales/zh-TW/book/ch07/README.md",
            "TW-07-014": "locales/zh-TW/book/ch07/README.md",
            "TW-13-023": "locales/zh-TW/book/ch13/README.md",
            "TW-13-043": "locales/zh-TW/book/ch13/README.md",
        }
        for path, (before_sha, after_sha, edits) in SURFACE_EDITS.items():
            with self.subTest(path=path):
                before = git_bytes(BASE_REVISION, path)
                self.assertEqual(sha256(before), before_sha)
                before_text = before.decode("utf-8")
                expected = before_text
                for old, new, occurrences in edits:
                    self.assertEqual(before_text.count(old), occurrences)
                    expected = expected.replace(old, new, occurrences)
                after = (ROOT / path).read_text(encoding="utf-8")
                self.assertEqual(after, expected)
                self.assertEqual(sha256(after.encode("utf-8")), after_sha)

        for item_id, path in title_ids.items():
            with self.subTest(item_id=item_id):
                item = self.items[item_id]
                readme = (ROOT / path).read_text(encoding="utf-8")
                self.assertIn(f"[{item['title']}]({item_id}.md)", readme)

    def test_manifest_changes_require_substantive_reviews_and_publication_stays_blocked(self):
        manifest = load_json("localization/manifest.json")
        base_manifest = json.loads(git_bytes(BASE_REVISION, "localization/manifest.json"))
        current_entries = {row["id"]: row for row in manifest["entries"]}
        base_entries = {row["id"]: row for row in base_manifest["entries"]}
        self.assertEqual(set(current_entries), set(base_entries))
        rechecks_by_id = {}
        for record in self.register["substantive_rechecks"]:
            rechecks_by_id.setdefault(record["id"], []).append(record)
        for item_id, previous_entry in base_entries.items():
            current_entry = current_entries[item_id]
            if current_entry == previous_entry:
                continue
            if item_id in FIRST_PUBLICATION_IDS:
                continue
            with self.subTest(rechecked_item=item_id):
                changed_fields = {
                    key
                    for key in previous_entry
                    if previous_entry[key] != current_entry.get(key)
                }
                self.assertLessEqual(changed_fields, {"sources", "verified_at"})
                self.assertEqual(current_entry["target_path"], previous_entry["target_path"])
                self.assertEqual(current_entry["status"], previous_entry["status"])
                review_path = f"localization/reviews/{item_id}.json"
                review = load_json(review_path)
                item = self.items[item_id]
                body = (ROOT / current_entry["target_path"]).read_bytes()
                digest = sha256(body)
                self.assertEqual(item["body"].encode("utf-8"), body)
                self.assertEqual(item["source_ids"], current_entry["sources"])
                self.assertEqual(review["source_ids"], current_entry["sources"])
                self.assertEqual(current_entry["verified_at"], review["reviewed_at"])
                self.assertEqual(review["target_sha256"], digest)
                self.assertTrue(
                    any(
                        record.get("after_sha256") == digest
                        and record.get("review_path") == review_path
                        for record in rechecks_by_id.get(item_id, [])
                    ),
                    f"{item_id} changed without a matching append-only recheck",
                )

        for item_id in ITEM_EDITS:
            self.assertEqual(current_entries[item_id], base_entries[item_id], item_id)
        coverage = load_json("localization/tw-edition/coverage.json")
        self.assertEqual(coverage["publication_total_entries"], 765)
        self.assertLessEqual(
            coverage["core_reviewed_entries"], coverage["publication_total_entries"]
        )
        self.assertFalse(coverage["publication_ready"])


if __name__ == "__main__":
    unittest.main()
