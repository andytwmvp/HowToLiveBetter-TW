"""Guard high-risk reader wording and remove editorial notes from published copy."""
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
BASE_REVISION = "c430819f7d0e7b4b3141215e7393a4f5532d474b"

EDITORIAL_NOTES = {
    "TW-01-001": "以國道、計程車後座、接駁車、幼童乘坐和碰撞後求援為情境。",
    "TW-01-002": "以機車通勤、乘客配戴、微型電動二輪車法規差異、交通部機車騎士死亡統計及標檢局實際抽測為核心。",
    "TW-01-007": "並分列18歲以上及30至39歲調查盛行率、說明樣本母數限制；保留急症先119、持續異常由醫療人員判斷、不自行停藥或加藥。",
    "TW-01-008": "加入2025年服務受檢者的異常指標統計並明確區分調查盛行率、行政服務母數及全體人口；維持公費資格不取代症狀評估與確診後追蹤。",
    "TW-01-017": "政策公告日2024-12-24、擴大服務日2025-01-01分列；不是醫師或法定資格核定。",
    "TW-01-018": "公告與實施日期分列，非個案醫療、伴侶關係或給付核定。",
    "TW-01-022": "月份專欄只記已知月份，不虛構實際刊日。",
    "TW-01-024": "月份專欄只記已知月份，不虛構實際刊日。",
    "TW-01-036": "專業業者導則與民眾求助指引分開，未以過期IAEA頁面或業者門檻替一般民眾提供安全距離；不代表現場安全鑑定。",
}

OLD_QUESTIONS = {
    "TW-01-010": "我知道台灣兒童安全座椅的年齡、體型、後向上限及計程車例外不等於安全嗎？",
    "TW-13-018": "我已理解「發現有人觸電先遠離並安全斷電，再撥119評估呼吸」的臺灣即時應變、適用限制與何時撥119嗎？",
    "TW-01-047": "我已理解「胃鏡依症狀、家族史與胃黏膜風險評估，HP公費檢測不是人人胃鏡普篩」的台灣適用、限制與求助方式嗎？",
}

NEW_QUESTIONS = {
    "TW-01-010": "我會依孩子的年齡、身高、體重與座椅說明選擇合適的兒童約束裝置，也知道計程車的法規例外不代表不使用適當約束裝置就安全嗎？",
    "TW-13-018": "看到有人觸電時，我會先提醒旁人遠離並撥119；只有能在乾燥、安全的位置操作時才切電，確認電源隔離後才接近查看呼吸嗎？",
    "TW-01-047": "我知道公費幽門螺旋桿菌（HP）糞便抗原檢測不等於胃鏡篩檢，胃鏡仍應依症狀與個人風險評估嗎？",
}

OLD_GASTRIC_TITLE = "胃鏡依症狀、家族史與胃黏膜風險評估，HP公費檢測不是人人胃鏡普篩"
NEW_GASTRIC_TITLE = "公費幽門螺旋桿菌（HP）檢測不是胃鏡；胃鏡依症狀與個人風險評估"


def load_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def sha256(value):
    return hashlib.sha256(value).hexdigest()


def expected_edits():
    edits = {
        item_id: [{"field": "body", "from": "\n\n" + note, "to": "", "occurrences": 1}]
        for item_id, note in EDITORIAL_NOTES.items()
    }
    for item_id in ("TW-01-010", "TW-13-018"):
        edits[item_id] = [{
            "field": "question",
            "from": OLD_QUESTIONS[item_id],
            "to": NEW_QUESTIONS[item_id],
            "occurrences": 1,
        }]
    edits["TW-01-047"] = [
        {"field": "title", "from": OLD_GASTRIC_TITLE, "to": NEW_GASTRIC_TITLE, "occurrences": 1},
        {"field": "body", "from": "# " + OLD_GASTRIC_TITLE, "to": "# " + NEW_GASTRIC_TITLE, "occurrences": 1},
        {"field": "body", "from": "衛福部公告提到HP感染盛行率約30%", "to": "衛福部公告提到幽門螺旋桿菌感染盛行率約30%", "occurrences": 1},
        {"field": "body", "from": "既往HP結果", "to": "既往幽門螺旋桿菌檢測結果", "occurrences": 1},
        {"field": "body", "from": "2026年公費HP糞便抗原檢測", "to": "2026年公費幽門螺旋桿菌糞便抗原檢測", "occurrences": 1},
        {"field": "body", "from": "公費HP糞便抗原檢測", "to": "公費幽門螺旋桿菌糞便抗原檢測", "occurrences": 1},
        {"field": "body", "from": "HP歸因比例", "to": "幽門螺旋桿菌歸因比例", "occurrences": 1},
        {"field": "question", "from": OLD_QUESTIONS["TW-01-047"], "to": NEW_QUESTIONS["TW-01-047"], "occurrences": 1},
    ]
    return edits


class ReaderCopySafetyLanguage20261206Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_runtime = json.loads(git_bytes(BASE_REVISION, "localization/tw-edition/runtime.json"))
        cls.base_items = {item["id"]: item for item in cls.base_runtime["items"]}
        cls.runtime = load_json("localization/tw-edition/runtime.json")
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.base_register = json.loads(git_bytes(
            BASE_REVISION, "localization/retroactive-review-register-20261019.json"
        ))
        cls.register = load_json("localization/retroactive-review-register-20261019.json")

    def test_all_copy_edits_are_exact_and_append_history(self):
        base_rows = self.base_register["reader_copy_cleanups"]
        current_rows = self.register["reader_copy_cleanups"]
        self.assertEqual(current_rows[:len(base_rows)], base_rows)
        new_rows = [
            row for row in current_rows
            if git_history.rewritten_revision(row.get("prior_revision")) == BASE_REVISION
            and row.get("transform") == "reader_copy_cleanup_v6"
        ]
        expected = expected_edits()
        self.assertEqual([row["id"] for row in new_rows], list(expected))

        for record in new_rows:
            item_id = record["id"]
            before = self.base_items[item_id]
            current = self.items[item_id]
            self.assertEqual(record["edits"], expected[item_id])
            historical = [
                (old, new)
                for old, new, edge in audit._historical_reader_copy_edges(ROOT, item_id)
                if edge == record
            ]
            self.assertEqual(len(historical), 1, item_id)
            historical_before, historical_after = historical[0]
            self.assertEqual(historical_before, before)
            self.assertTrue(
                audit.documented_reader_item_cleanup(
                    historical_before, historical_after, record
                )
            )
            self.assertEqual(
                audit.apply_reader_copy_field_edits(historical_before, record),
                historical_after,
            )
            self.assertEqual(
                (ROOT / current["target_path"]).read_text(encoding="utf-8"), current["body"]
            )

    def test_internal_editing_summaries_are_not_published_article_text(self):
        for item_id, note in EDITORIAL_NOTES.items():
            item = self.items[item_id]
            markdown = (ROOT / item["target_path"]).read_text(encoding="utf-8")
            self.assertNotIn(note, item["body"])
            self.assertNotIn(note, markdown)

    def test_emergency_question_matches_safe_electrical_sequence(self):
        item = self.items["TW-13-018"]
        self.assertEqual(item["question"], NEW_QUESTIONS["TW-13-018"])
        self.assertIn("先警告旁人遠離並撥119", item["body"])
        self.assertIn("確認電源已安全隔離後才能接近", item["body"])
        self.assertNotIn(OLD_QUESTIONS["TW-13-018"], item["question"])

    def test_child_seat_question_describes_action_and_legal_exception(self):
        item = self.items["TW-01-010"]
        self.assertEqual(item["question"], NEW_QUESTIONS["TW-01-010"])
        self.assertIn("不代表抱著孩子、讓孩子站立或不使用任何適當約束方式就是安全", item["body"])

    def test_hp_abbreviation_is_defined_in_title_and_all_reader_outputs_match(self):
        item = self.items["TW-01-047"]
        self.assertEqual(item["title"], NEW_GASTRIC_TITLE)
        self.assertIn("幽門螺旋桿菌（HP）", item["title"])
        self.assertNotIn("HP感染", item["body"])
        self.assertNotIn("既往HP結果", item["body"])
        self.assertEqual(item["question"], NEW_QUESTIONS["TW-01-047"])
        entry = next(e for e in load_json("localization/manifest.json")["entries"] if e["id"] == "TW-01-047")
        self.assertEqual(entry["title"], item["title"])
        readme = (ROOT / "locales/zh-TW/book/ch01/README.md").read_text(encoding="utf-8")
        self.assertIn(f"[{NEW_GASTRIC_TITLE}](TW-01-047.md)", readme)
        self.assertNotIn(OLD_GASTRIC_TITLE, readme)


if __name__ == "__main__":
    unittest.main()
