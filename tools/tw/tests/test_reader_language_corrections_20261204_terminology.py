"""Validate the 2026-12-04 terminology and reader-language correction batch."""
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
BASE_REVISION = "f9bca2b451d51ecde14451221255b64faac4b05c"
AFTER_REVISION = "d84b331656cd4a22a7797bc94bafec42ebc99028"

EXPECTED_EDITS = {
    "TW-01-008": [
        ("title", "臺灣30歲起成人預防保健與血糖：公費年齡間隔、紅字及高風險追蹤",
         "臺灣30歲起成人預防保健與血糖：公費資格、檢查間隔、紅字及高風險追蹤", 1),
    ],
    "TW-01-009": [
        ("title", "臺灣通勤與返鄉不酒駕不分心：疲勞、行動裝置與替代交通",
         "臺灣通勤與返鄉安全：不酒駕、不分心，留意疲勞並安排替代交通", 1),
    ],
    "TW-01-011": [
        ("title", "紗窗不是兒童防墜網：臺灣公寓與租屋窗邊、陽台及逃生兼顧",
         "紗窗不是兒童防墜網：臺灣公寓與租屋須兼顧防墜和逃生", 1),
    ],
    "TW-02-015": [
        ("title", "把短時間活動放進日常：走安全路線，不追車趕樓梯",
         "把短時間活動放進日常：安全步行，不為趕車或爬樓梯冒險", 1),
    ],
    "TW-13-021": [
        ("title", "化學品入眼或沾皮膚：分清沖洗、粉末分流與求援",
         "化學品濺入眼睛或沾到皮膚：如何沖洗與求援", 1),
    ],
    "TW-13-028": [
        ("title", "疑似失溫先避風除濕、輕柔保暖；意識異常打119",
         "疑似失溫時，先避風、脫去濕衣並輕柔保暖；意識異常打119", 1),
        ("question",
         "我已理解「疑似失溫先避風除濕、輕柔保暖；意識異常打119」的臺灣適用情境、立即處置及風險嗎？",
         "若有人疑似失溫，我是否會先協助避風、脫去濕衣並輕柔保暖，意識異常時立即打119？", 1),
    ],
    "TW-13-039": [
        ("title", "在臺灣救人受傷或支出費用：先確保安全、就醫，再確認權益",
         "協助救人時受傷或墊付費用：先確保安全、就醫，再確認權益", 1),
    ],
    "TW-17-007": [
        ("title", "長期失能照護服務：先撥1966申請評估",
         "需要長照服務，先撥1966申請評估", 1),
        ("question",
         "我已理解「長期失能照護服務：先撥1966申請評估」的臺灣適用對象、費用、來源與例外嗎？",
         "家人有長照需求時，我是否知道可撥1966申請評估，並由照管中心確認資格與服務？", 1),
    ],
    "TW-24-007": [
        ("title", "急診依檢傷危急程度排序，不能以先到先看推論權益",
         "急診依檢傷安排處置先後；等候時若病情惡化，立即告知醫護", 1),
        ("question",
         "我已理解「急診依檢傷危急程度排序，不能以先到先看推論權益」的臺灣適用條件、費用、來源與例外嗎？",
         "急診等候時若病情惡化，我是否會立即告知醫護人員並請求重新評估？", 1),
    ],
    "TW-25-003": [
        ("title", "遺體接運與火化分開安排；火化及安葬須先取得許可",
         "安排遺體接運、火化及安葬時，分別確認適用規定", 1),
    ],
    "TW-25-004": [
        ("title", "死因有疑點先提出，證據保全與司法解剖不可混為一談",
         "對死因或醫療處置有疑問：向醫師、警方或檢察機關反映並保留資料", 1),
    ],
    "TW-25-008": [
        ("title", "查業者許可與真正契約對象，代辦授權不要連財產一起交出",
         "委託殯葬代辦時，只授權必要事項，不授權代領款或處分財產", 1),
    ],
    "TW-26-009": [
        ("title", "著作權通知與回復，按臺灣法定流程辦理",
         "著作權通知與回復通知：依臺灣法定流程及期限辦理", 1),
    ],
    "TW-26-011": [
        ("title", "主機先從可維護、可復原的小規模開始",
         "架設網站時，先選易維護、可復原的主機方案，再依需求擴充", 1),
    ],
}

EXPECTED_SURFACE_EDITS = {
    "locales/zh-TW/book/ch01/README.md": [
        ("30歲起成人預防保健、血糖紅字追蹤", EXPECTED_EDITS["TW-01-008"][0][2], 1),
        ("臺灣不酒駕、不分心，疲勞應改交通方式", EXPECTED_EDITS["TW-01-009"][0][2], 1),
        ("紗窗不防墜、公寓陽台與逃生路線", EXPECTED_EDITS["TW-01-011"][0][2], 1),
    ],
    "locales/zh-TW/book/ch02/README.md": [
        ("把短時間活動放進日常：走安全路線，不追車趕樓梯",
         EXPECTED_EDITS["TW-02-015"][0][2], 1),
    ],
    "locales/zh-TW/book/ch13/README.md": [
        ("燒燙傷立即冷水沖洗，依臺灣沖脫泡蓋送分流就醫",
         "燒燙傷先離開熱源並降溫；按傷勢分流就醫或撥119", 1),
        ("化學物濺眼或沾身：迅速沖洗，遇水反應乾粉須先辨識",
         EXPECTED_EDITS["TW-13-021"][0][2], 1),
        ("疑似失溫先擋風換乾衣輕柔保暖，意識異常立即119",
         EXPECTED_EDITS["TW-13-028"][0][2], 1),
        ("在臺灣救人受傷或產生費用：先就醫保全證據，再核對法律責任與協助資格",
         EXPECTED_EDITS["TW-13-039"][0][2], 1),
    ],
    "locales/zh-TW/book/ch17/README.md": [
        ("有長照需求可撥1966，申請照管評估", EXPECTED_EDITS["TW-17-007"][0][2], 1),
    ],
    "locales/zh-TW/book/ch24/README.md": [
        ("急診依檢傷危急程度排序，不能以先到先看推論權益",
         EXPECTED_EDITS["TW-24-007"][0][2], 1),
    ],
    "locales/zh-TW/book/ch25/README.md": [
        ("接運、保存及火化分開確認，先有必要證明與許可",
         EXPECTED_EDITS["TW-25-003"][0][2], 1),
        ("死因有疑點先提出，證據保全與司法解剖不可混為一談",
         EXPECTED_EDITS["TW-25-004"][0][2], 1),
        ("查業者許可與真正契約對象，代辦授權不要連財產一起交出",
         EXPECTED_EDITS["TW-25-008"][0][2], 1),
    ],
    "locales/zh-TW/book/ch26/README.md": [
        ("著作權通知與回復，使用臺灣法定流程", EXPECTED_EDITS["TW-26-009"][0][2], 1),
        ("主機先從可維護、可復原的小規模開始", EXPECTED_EDITS["TW-26-011"][0][2], 1),
    ],
}


def load_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


class ReaderLanguageTerminology20261204Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = load_json("localization/tw-edition/runtime.json")
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.register = load_json("localization/retroactive-review-register-20261019.json")

    def test_copy_edits_replay_from_exact_prior_version_and_preserve_reviews(self):
        records = {
            row["id"]: row
            for row in self.register["reader_copy_cleanups"]
            if git_history.rewritten_revision(row.get("prior_revision")) == BASE_REVISION
            and row.get("transform") == "reader_copy_cleanup_v6"
        }
        self.assertEqual(set(records), set(EXPECTED_EDITS))
        base_runtime = json.loads(git_bytes(BASE_REVISION, "localization/tw-edition/runtime.json"))
        base_items = {item["id"]: item for item in base_runtime["items"]}
        after_runtime = json.loads(git_bytes(AFTER_REVISION, "localization/tw-edition/runtime.json"))
        after_items = {item["id"]: item for item in after_runtime["items"]}
        for item_id, expected in EXPECTED_EDITS.items():
            with self.subTest(item_id=item_id):
                record = records[item_id]
                prior = base_items[item_id]
                current = after_items[item_id]
                expected_edits = [
                    {"field": field, "from": old, "to": new, "occurrences": count}
                    for field, old, new, count in expected
                ]
                expected_edits.append({
                    "field": "body",
                    "from": "# " + prior["title"],
                    "to": "# " + current["title"],
                    "occurrences": 1,
                })
                self.assertEqual(record["edits"], expected_edits)
                self.assertEqual(git_history.rewritten_revision(record["prior_revision"]), BASE_REVISION)
                self.assertTrue(audit.documented_reader_item_cleanup(prior, current, record))
                self.assertEqual(current["title"], expected[0][2])
                self.assertEqual(
                    git_bytes(AFTER_REVISION, current["target_path"]).decode("utf-8"),
                    current["body"],
                )
                after_sha = hashlib.sha256(current["body"].encode("utf-8")).hexdigest()
                self.assertEqual(record["after_sha256"], after_sha)
                review = json.loads(git_bytes(AFTER_REVISION, f"localization/reviews/{item_id}.json"))
                self.assertEqual(review["target_sha256"], after_sha)
                self.assertEqual(review["source_reviewed_sha256"], record["before_sha256"])
                self.assertEqual(
                    review["reader_copy_cleanup"],
                    {
                        "transform": "reader_copy_cleanup_v6",
                        "before_sha256": record["before_sha256"],
                        "after_sha256": record["after_sha256"],
                        "before_reader_sha256": record["before_reader_sha256"],
                        "after_reader_sha256": record["after_reader_sha256"],
                    },
                )
                prior_review = json.loads(git_bytes(BASE_REVISION, f"localization/reviews/{item_id}.json"))
                expected_review = dict(prior_review)
                expected_review["target_sha256"] = record["after_sha256"]
                expected_review["source_reviewed_sha256"] = record["before_sha256"]
                expected_review["reader_copy_cleanup"] = review["reader_copy_cleanup"]
                self.assertEqual(review, expected_review)

    def test_chapter_navigation_replays_exactly_from_base(self):
        self.assertEqual(
            set(EXPECTED_SURFACE_EDITS),
            {
                "locales/zh-TW/book/ch01/README.md",
                "locales/zh-TW/book/ch02/README.md",
                "locales/zh-TW/book/ch13/README.md",
                "locales/zh-TW/book/ch17/README.md",
                "locales/zh-TW/book/ch24/README.md",
                "locales/zh-TW/book/ch25/README.md",
                "locales/zh-TW/book/ch26/README.md",
            },
        )
        for path, edits in EXPECTED_SURFACE_EDITS.items():
            with self.subTest(path=path):
                before = git_bytes(BASE_REVISION, path).decode("utf-8")
                expected = before
                for old, new, occurrences in edits:
                    self.assertEqual(occurrences, expected.count(old))
                    expected = expected.replace(old, new, occurrences)
                self.assertEqual(git_bytes(AFTER_REVISION, path).decode("utf-8"), expected)


if __name__ == "__main__":
    unittest.main()
