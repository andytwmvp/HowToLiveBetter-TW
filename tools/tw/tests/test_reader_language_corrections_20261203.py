import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import retroactive_audit as audit


ROOT = Path(__file__).resolve().parents[3]
BASE_REVISION = "63ea3a91975a8ab9a486c5d72d04ba8763235aa5"
EXPECTED_EDITS = {
    "TW-01-014": [("效益是辨識感染、預防可避免暴露及及早追蹤", "效益是及早辨識感染、降低可避免的感染風險並安排追蹤", 1)],
    "TW-13-014": [("涼水、乾淨布料及及早移離熱源通常不需另購用品。", "先離開熱源，再用涼水和乾淨布料處理，通常不需另購用品。", 1)],
    "TW-20-014": [("不要自行套用成人或國外補充劑劑量給嬰兒。", "不要把成人或國外的補充劑量直接套用在嬰兒身上。", 1)],
    "TW-01-019": [
        ("向院所領管", "向院所領取採便管", 1),
        ("領管、採樣、送回及陽性進一步大腸鏡", "領取採便管、採樣與送回，以及陽性後續的大腸鏡評估", 1),
    ],
    "TW-01-023": [("需預留領管、採便、回管、取結果、服藥及複驗時間。", "需預留領取採檢管、採便、將檢體送回、查詢結果、服藥及複驗所需時間。", 1)],
    "TW-02-011": [("穿著合適鞋子", "穿著合適的鞋子", 1)],
    "TW-07-007": [("不得將人戶數當成申請或核准機率", "不得將表列戶數或人數解讀為申請或核准機率", 1)],
    "TW-07-002": [("勞務提供地地方政府", "勞務提供地的地方政府", 1)],
    "TW-19-006": [("勞務提供地地方政府", "勞務提供地的地方政府", 2)],
    "TW-19-007": [("勞務提供地地方政府", "勞務提供地的地方政府", 1)],
    "TW-19-023": [("勞務提供地地方政府", "勞務提供地的地方政府", 1)],
    "TW-26-008": [("勞務提供地地方政府", "勞務提供地的地方政府", 1)],
    "TW-16-001": [("忘記吃藥時核對該藥藥袋、仿單或詢問藥師", "忘記吃藥時，先查看藥袋或藥品仿單；不確定時詢問藥師", 1)],
    "TW-16-011": [("請醫師寫下下次回診、抽血與影像日期", "請醫師註明下次回診、抽血與影像檢查日期", 1)],
    "TW-02-028": [("各吃一週超加工與非超加工菜單，中間間隔兩週", "分別吃一週超加工與非超加工菜單，兩次飲食介入之間相隔兩週", 1)],
    "TW-02-042": [
        ("不要只為通風而機械式開窗", "不要只為了通風就不分情況地開窗", 1),
        ("一項2025年台灣研究以典型台式廚房建立經驗驗證的電腦流體模擬。", "一項2025年台灣研究以典型台式廚房為對象，使用經驗證的計算流體力學（CFD）模型進行模擬。", 1),
    ],
    "TW-13-027": [
        ("若位置危險，應移到附近可確認的安全處，不能機械式原地不動。", "原地有落石、溪水暴漲或車流等立即危險時，應先移到附近可確認的安全處再待援。", 1),
        ("# 臺灣山區迷路或車困：先移到安全處、撥119並回報座標", "# 臺灣山區迷路或車輛受困：先移到安全處、撥119並回報座標", 1),
    ],
    "TW-13-020": [("# 疑似中毒不要催吐：重症立即119，其他先問毒藥物中心", "# 疑似中毒不要催吐：重症打119，其他先聯絡毒藥物防治諮詢中心", 1)],
    "TW-13-029": [("不用嘴吸毒", "不用嘴吸出毒液", 1)],
    "TW-13-033": [
        ("夜宿高度改變", "過夜地點海拔快速升高", 1),
        ("住宿高度", "住宿地點的海拔", 1),
    ],
    "TW-25-004": [("醫療法第71條規定病人的病歷複製權與費用", "醫療法第71條規定病歷複製本的提供及相關費用", 1)],
    "TW-25-008": [("不把所有工作人員都必須具同一張證照當成法律。", "不應把「所有工作人員都必須具備同一張證照」當成法律規定。", 1)],
    "TW-25-009": [("勞保家屬死亡給付是被保險人的父母、配偶或子女死亡", "勞保家屬死亡給付，是指被保險人的父母、配偶或子女死亡時，依規定請領的給付", 1)],
    "TW-25-012": [
        ("境外與數位資產等待核項目", "境外與數位資產待查核項目", 1),
        ("不論有無應納稅額均應據實申報；", "不論有無應納稅額均應據實申報。", 1),
    ],
    "TW-26-006": [("保存貼文網址、含網址、帳號及發布時間的頁面截圖與威脅對話", "保存貼文網址，以及能顯示網址、帳號及發布時間的頁面截圖與威脅對話", 1)],
    "TW-26-011": [
        (
            "用新臺幣把月費、流量、備份、網域、寄信、告警及工時算完整；設定費用上限與用量警示。測試資料可移出、帳號能交接及供應商倒閉或停權時如何恢復。\n\n主機月費之外另算流量、域名、備份、警報、轉出費與維運工時；NICS是重要的資安實務參考，但不是所有民間企業一律適用同等級政府強制標準。",
            "以新臺幣估算月費、流量、備份、網域名稱、郵件寄送、告警、資料轉出費用及維運工時成本，並設定費用上限與用量警示；測試資料能否匯出、帳號能否交接，以及供應商倒閉或停權時能否復原。國家資通安全研究院（NICS）的指引是重要的資安實務參考，但不代表所有民間企業都必須遵循同等級的政府強制標準。",
            1,
        ),
        ("不等於所有民間小站都有相同法定標準", "不代表所有民間小型網站都須遵循同等級的法定標準", 1),
    ],
}
ITEM_IDS = set(EXPECTED_EDITS)


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class ReaderLanguageCorrectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = load_json("localization/tw-edition/runtime.json")
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.register = load_json("localization/retroactive-review-register-20261019.json")
        cls.records = [
            record for record in cls.register["reader_copy_cleanups"]
            if record.get("transform") == "reader_copy_cleanup_v5"
            and record.get("id") in ITEM_IDS
        ]

    def test_exact_reader_copy_edits_preserve_review_and_runtime_contracts(self):
        self.assertEqual({record["id"] for record in self.records}, ITEM_IDS)
        self.assertEqual(len(self.records), len(ITEM_IDS))
        for record in self.records:
            item_id = record["id"]
            self.assertEqual(
                record["edits"],
                [
                    {"from": old, "to": new, "occurrences": count}
                    for old, new, count in EXPECTED_EDITS[item_id]
                ],
            )
            current = self.items[item_id]
            prior_runtime = audit._git_json(
                ROOT, record["prior_revision"], "localization/tw-edition/runtime.json"
            )
            prior = next(item for item in prior_runtime["items"] if item["id"] == item_id)
            self.assertEqual(record["prior_revision"], BASE_REVISION)
            self.assertTrue(audit.documented_reader_item_cleanup(prior, current, record))
            audit.validate_reader_copy_cleanup_history(ROOT, record, current)
            self.assertEqual(
                (ROOT / current["target_path"]).read_text(encoding="utf-8"),
                current["body"],
            )
            self.assertEqual(
                hashlib.sha256(current["body"].encode("utf-8")).hexdigest(),
                load_json(f"localization/reviews/{item_id}.json")["target_sha256"],
            )

    def test_correction_log_appends_without_rewriting_prior_history(self):
        prior = audit._git_json(
            ROOT, BASE_REVISION, "localization/retroactive-review-register-20261019.json"
        )
        old_rows = prior["reader_copy_cleanups"]
        new_rows = self.register["reader_copy_cleanups"]
        self.assertEqual(new_rows[:len(old_rows)], old_rows)
        self.assertEqual(len(new_rows), len(old_rows) + len(ITEM_IDS))

    def test_corrections_remove_confirmed_typos(self):
        forbidden = (
            "及及早",
            "補充劑劑量",
            "勞務提供地地方政府",
            "忘記吃藥時核對該藥藥袋",
            "請醫師寫下下次回診",
            "中間間隔兩週",
            "經驗驗證的電腦流體模擬",
            "只為通風而機械式開窗",
            "不能機械式原地不動",
            "病人的病歷複製權與費用",
            "具同一張證照當成法律",
            "境外與數位資產等待核項目",
            "保存貼文網址、含網址",
            "用新臺幣把月費",
            "主機月費之外另算流量、域名",
            "人戶數",
            "領管",
            "回管",
            "穿著合適鞋子",
            "不用嘴吸毒",
            "夜宿高度",
            "住宿高度",
            "山區迷路或車困",
            "其他先問毒藥物中心",
            "不等於所有民間小站",
        )
        for item_id in ITEM_IDS:
            body = self.items[item_id]["body"]
            for typo in forbidden:
                self.assertNotIn(typo, body)

    def test_chapter_navigation_labels_match_corrected_titles(self):
        navigation = (ROOT / "locales/zh-TW/book/ch13/README.md").read_text(encoding="utf-8")
        self.assertIn(
            "[疑似中毒不要催吐：重症打119，其他先聯絡毒藥物防治諮詢中心](TW-13-020.md)",
            navigation,
        )
        self.assertIn(
            "[臺灣山區迷路或車輛受困：先移到安全處、撥119並回報座標](TW-13-027.md)",
            navigation,
        )

    def test_record_rejects_unlisted_or_wrong_count_changes(self):
        record = next(record for record in self.records if record["id"] == "TW-20-014")
        prior_runtime = audit._git_json(
            ROOT, BASE_REVISION, "localization/tw-edition/runtime.json"
        )
        prior = next(item for item in prior_runtime["items"] if item["id"] == record["id"])
        broken = dict(record)
        broken["edits"] = [dict(record["edits"][0], occurrences=999)]
        self.assertFalse(audit.documented_reader_item_cleanup(prior, self.items[record["id"]], broken))
        changed = dict(self.items[record["id"]])
        changed["body"] += "未登錄的文字。"
        self.assertFalse(audit.documented_reader_item_cleanup(prior, changed, record))


if __name__ == "__main__":
    unittest.main()
