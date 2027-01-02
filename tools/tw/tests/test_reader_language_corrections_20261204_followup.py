"""Validate follow-up reader-language corrections and their append-only history."""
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
BASE_REVISION = "4ef360ce64816a92626e7618e65438d7583a80b2"
FOLLOWUP_OUTPUT_REVISION = "f9bca2b451d51ecde14451221255b64faac4b05c"

EXPECTED_EDITS = {
    "TW-01-001": [
        ("question", "我知道在臺灣全車搭乘都要正確繫安全帶，並能區分交通事故總數和未繫安全帶事故率嗎？",
         "我知道在臺灣，車上乘員都要依規定繫妥安全帶，也知道交通事故總數不能直接當成未繫安全帶的事故率嗎？", 1),
    ],
    "TW-01-006": [
        ("title", "臺灣電動二輪車電池與充電：租屋、社區避難通道和火災分流",
         "臺灣電動二輪車電池與充電：租屋、社區避難通道與起火處置", 1),
        ("body", "# 臺灣電動二輪車電池與充電：租屋、社區避難通道和火災分流",
         "# 臺灣電動二輪車電池與充電：租屋、社區避難通道與起火處置", 1),
        ("question", "我的電動車充電器與電池相容，而且充電位置不堵住社區或住處的逃生動線嗎？",
         "我的電動二輪車充電器與電池相容，而且充電位置不會堵住住處或社區的逃生動線嗎？", 1),
    ],
    "TW-02-033": [
        ("question", "辣椒攝取頻率與全因或心血管死亡研究實際觀察到什麼？台灣讀者需要為此增加吃辣次數嗎？",
         "辣椒攝取頻率與全因死亡、心血管疾病死亡的研究實際觀察到什麼？臺灣讀者需要為此增加吃辣次數嗎？", 1),
    ],
    "TW-02-036": [
        ("body", "泡浴缸是日本值得討論的生活文化。", "在浴缸泡澡是日本值得了解的生活文化之一。", 1),
        ("body", "再浸泡熱水浴缸", "接著再進入裝有熱水的浴缸泡澡", 1),
    ],
    "TW-02-038": [
        ("question", "少睡後如何安排恢復；即時回補和週末補眠研究能回答什麼？",
         "少睡後如何安排補眠？立即補睡和週末補眠的研究能回答什麼？", 1),
    ],
    "TW-07-003": [
        ("title", "負擔不起律師費仍先處理期限，法律諮詢與律師扶助分開申請",
         "負擔不起律師費，先處理期限並分清法律諮詢與法扶律師申請", 1),
        ("body", "# 負擔不起律師費，先處理期限並分清法律諮詢與律師扶助",
         "# 負擔不起律師費，先處理期限並分清法律諮詢與法扶律師申請", 1),
        ("body", "分會預約及律師扶助申請轉3，或先用基金會線上系統預約，再按指定方式向分會提出申請。轉3是申請預約，不是法律諮詢。",
         "要預約分會或申請法扶律師，請按3；也可先用基金會線上系統預約，再依指定方式向分會提出申請。按3是申請預約，不是法律諮詢。", 1),
        ("body", "不要把電話諮詢、面談諮詢、律師扶助及檢警訊問陪同當成同一服務",
         "不要把電話諮詢、面談諮詢、申請法扶律師及檢警訊問陪同當成同一服務", 1),
        ("question", "已記錄案件與期限，分清諮詢及律師扶助，並知道等待核定不會自動延長法院期限嗎？",
         "我是否已記下案件期限、分清法律諮詢與法扶律師申請，並知道等待審查不會自動延長法院期限？", 1),
    ],
    "TW-13-020": [
        ("title", "疑似中毒不要催吐：重症立即119，其他先問毒藥物中心",
         "疑似中毒不要催吐：重症打119，其他先聯絡毒藥物防治諮詢中心", 1),
        ("question", "我已理解「疑似中毒不要催吐：重症立即119，其他先問毒藥物中心」的臺灣適用情境、處置及風險嗎？",
         "疑似中毒時，我是否知道哪些情況要立即撥119，以及其他情況如何聯絡毒藥物防治諮詢中心？", 1),
    ],
    "TW-13-029": [
        ("body", "不割傷口、不用嘴吸出毒液、不冰敷",
         "不割開傷口、不用嘴吸出毒液、不冰敷", 1),
    ],
    "TW-13-035": [
        ("title", "臺灣山泉與溪水不能生飲：微生物須處理，化學汙染煮沸仍有風險",
         "臺灣山泉與溪水不要直接飲用：微生物與化學汙染處理方式不同", 1),
        ("body", "# 臺灣山泉與溪水不能生飲：微生物須處理，化學汙染煮沸仍有風險",
         "# 臺灣山泉與溪水不要直接飲用：微生物與化學汙染處理方式不同", 1),
    ],
    "TW-16-007": [
        ("title", "糖尿病眼底與足部評估按類型、風險及醫師建議追蹤",
         "糖尿病眼底和足部檢查，依病程和風險安排", 1),
        ("question", "我已瞭解「糖尿病眼底與足部評估按類型、風險及醫師建議追蹤」的個別適用條件、就醫費用、風險與來源限制嗎？",
         "我是否知道糖尿病眼底檢查與足部評估的時間和頻率，應依糖尿病類型、檢查結果與個人風險安排？", 1),
    ],
    "TW-16-011": [
        ("title", "B型肝炎帶原先分層風險追蹤，再決定肝癌監測與抗病毒治療",
         "慢性B型肝炎依風險追蹤，不自行停藥或套用固定檢查間隔", 1),
        ("question", "我已瞭解「B型肝炎帶原先分層風險追蹤，再決定肝癌監測與抗病毒治療」的個別適用條件、就醫費用、風險與來源限制嗎？",
         "我是否知道慢性B型肝炎的追蹤和肝癌監測要依風險安排，且不能自行停藥或套用固定間隔？", 1),
    ],
    "TW-17-006": [
        ("title", "臺灣以房養老有銀行逆向抵押貸款，簽約前評估代價",
         "臺灣有銀行提供以房養老貸款，簽約前先評估代價", 1),
        ("body", "# 臺灣以房養老有銀行逆向抵押貸款，簽約前評估代價",
         "# 臺灣有銀行提供以房養老貸款，簽約前先評估代價", 1),
        ("question", "我已理解「臺灣以房養老有銀行逆向抵押貸款，簽約前評估代價」的臺灣適用對象、費用、來源與例外嗎？",
         "我是否已比較銀行提供的書面貸款試算、利息與費用，並評估日後搬遷或照護需求改變時的影響？", 1),
    ],
    "TW-22-011": [
        ("body", "聚餐、旅行泡湯、回家泡浴缸，或到三溫暖蒸三溫暖前喝了酒，都先把入浴行程往後挪。",
         "喝酒後若原本計畫泡湯、在家泡澡或使用三溫暖，先把入浴行程往後挪；旅行途中或聚餐後也一樣。", 1),
        ("body", "就不要泡湯、泡浴缸或進三溫暖", "就不要泡湯、泡澡或使用三溫暖", 1),
        ("body", "不要用泡熱水、蒸三溫暖、冷水池或大量流汗來醒酒。",
         "不要靠泡熱水澡、使用三溫暖、泡冷水池或大量流汗來醒酒。", 1),
    ],
    "TW-26-003": [
        ("question", "已核對「開直播或經營影音服務前，先確認內容授權與服務規範」的法域、適用對象、官方來源與時間條件嗎？",
         "直播前，我是否確認使用素材的授權範圍、平台規範，以及可辨識入鏡者的拍攝與公開同意？", 1),
    ],
    "TW-26-005": [
        ("question", "已核對「平臺先確認賣家與責任，交易紀錄按實際法規保存」的法域、適用對象、官方來源與時間條件嗎？",
         "我是否清楚每筆交易的賣家、收款、出貨、退款和申訴由誰負責，並按規定保存必要交易紀錄？", 1),
    ],
    "TW-26-006": [
        ("question", "已核對「投稿留言遇到侵害，先保護當事人再分流處理」的法域、適用對象、官方來源與時間條件嗎？",
         "我是否已為檢舉、緊急處置和申復指定負責人及流程，並按內容類型分流處理？", 1),
    ],
    "TW-26-007": [
        ("question", "已核對「平台要求身分資料時，先確認用途和法定依據」的法域、適用對象、官方來源與時間條件嗎？",
         "平台要求身分資料時，我是否確認蒐集目的、必要範圍和法定依據，並避免公開傳送完整證件影像？", 1),
    ],
    "TW-26-008": [
        ("question", "已核對「未成年人直播、付費與有報酬工作，要分開確認」的法域、適用對象、官方來源與時間條件嗎？",
         "孩子直播、接廣告或取得報酬前，我是否分清使用服務、提供勞務和收取平台分潤等情形，並逐一確認適用規範？", 1),
    ],
    "TW-26-009": [
        ("question", "已核對「著作權通知與回復，按臺灣法定流程辦理」的法域、適用對象、官方來源與時間條件嗎？",
         "收到著作權通知或內容遭下架時，我是否保存通知、原始內容與授權文件，並依資訊儲存服務提供者的程序處理或提出回復通知？", 1),
    ],
    "TW-26-010": [
        ("question", "已核對「個資交給境外服務前，先盤點資料流向與限制」的法域、適用對象、官方來源與時間條件嗎？",
         "使用境外服務前，我是否盤點哪些個人資料會由誰、在哪裡、依何目的處理，並確認存取、保存與刪除方式？", 1),
    ],
    "TW-26-011": [
        ("question", "已核對「主機先從可維護、可復原的小規模開始」的法域、適用對象、官方來源與時間條件嗎？",
         "我是否依實際流量與可容許停機時間選擇主機，並確認監控、更新、備份和復原測試？", 1),
    ],
    "TW-26-012": [
        ("question", "已核對「個資外洩先止損、留證據，再依法通知與通報」的法域、適用對象、官方來源與時間條件嗎？",
         "發現個資外洩時，我是否先圍堵並保全紀錄，再依業者身分及適用規定處理通知、通報和復原？", 1),
    ],
    "TW-26-013": [
        ("question", "已核對「訂閱把價格、續扣與取消說清楚」的法域、適用對象、官方來源與時間條件嗎？",
         "我是否確認訂閱價格、續扣時間和取消方式；取消後也再次核對下期不會扣款？", 1),
    ],
}

SURFACE_EDITS = {
    "locales/zh-TW/book/ch07/README.md": [
        ("負擔不起律師費仍先處理期限，法律諮詢與律師扶助分開申請",
         "負擔不起律師費，先處理期限並分清法律諮詢與法扶律師申請", 1),
    ],
    "locales/zh-TW/book/ch13/README.md": [
        ("臺灣山泉與溪水不能生飲：微生物須處理，化學汙染煮沸仍有風險",
         "臺灣山泉與溪水不要直接飲用：微生物與化學汙染處理方式不同", 1),
    ],
    "locales/zh-TW/book/ch16/README.md": [
        ("糖尿病眼底與足部評估按類型、風險及醫師建議追蹤",
         "糖尿病眼底和足部檢查，依病程和風險安排", 1),
        ("B型肝炎帶原先分層風險追蹤，再決定肝癌監測與抗病毒治療",
         "慢性B型肝炎依風險追蹤，不自行停藥或套用固定檢查間隔", 1),
    ],
    "locales/zh-TW/book/ch17/README.md": [
        ("臺灣以房養老有銀行逆向抵押貸款，簽約前評估代價",
         "臺灣有銀行提供以房養老貸款，簽約前先評估代價", 1),
    ],
}


def load_json(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


class ReaderLanguageCorrectionsFollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = load_json("localization/tw-edition/runtime.json")
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.register = load_json("localization/retroactive-review-register-20261019.json")
        followup_runtime = json.loads(git_bytes(
            FOLLOWUP_OUTPUT_REVISION, "localization/tw-edition/runtime.json"
        ))
        cls.followup_items = {item["id"]: item for item in followup_runtime["items"]}
        cls.records = [
            row for row in cls.register["reader_copy_cleanups"]
            if git_history.rewritten_revision(row.get("prior_revision")) == BASE_REVISION
            and row.get("transform") == "reader_copy_cleanup_v6"
        ]

    def test_exact_reader_edits_preserve_ids_sources_and_sha_history(self):
        records = {row["id"]: row for row in self.records}
        self.assertEqual(set(records), set(EXPECTED_EDITS))
        self.assertEqual(len(records), len(EXPECTED_EDITS))
        base_runtime = json.loads(git_bytes(BASE_REVISION, "localization/tw-edition/runtime.json"))
        base_items = {item["id"]: item for item in base_runtime["items"]}
        for item_id, expected in EXPECTED_EDITS.items():
            with self.subTest(item_id=item_id):
                record = records[item_id]
                self.assertEqual(git_history.rewritten_revision(record["prior_revision"]), BASE_REVISION)
                self.assertEqual(
                    record["edits"],
                    [
                        {"field": field, "from": old, "to": new, "occurrences": count}
                        for field, old, new, count in expected
                    ],
                )
                before = base_items[item_id]
                current = self.followup_items[item_id]
                historical = [
                    (old, new, edge)
                    for old, new, edge in audit._historical_reader_copy_edges(ROOT, item_id)
                    if edge == record
                ]
                self.assertEqual(len(historical), 1)
                historical_before, historical_after, _ = historical[0]
                self.assertEqual(historical_before, before)
                self.assertTrue(
                    audit.documented_reader_item_cleanup(historical_before, historical_after, record)
                )
                self.assertEqual(
                    hashlib.sha256(historical_after["body"].encode("utf-8")).hexdigest(),
                    record["after_sha256"],
                )
                self.assertEqual(before["source_ids"], current["source_ids"])
                self.assertEqual(
                    git_bytes(FOLLOWUP_OUTPUT_REVISION, current["target_path"]).decode("utf-8"),
                    current["body"],
                )
                body_sha = hashlib.sha256(current["body"].encode("utf-8")).hexdigest()
                review = json.loads(git_bytes(
                    FOLLOWUP_OUTPUT_REVISION, f"localization/reviews/{item_id}.json"
                ))
                self.assertEqual(body_sha, record["after_sha256"])
                self.assertEqual(body_sha, review["target_sha256"])
                self.assertEqual(body_sha, review["reader_copy_cleanup"]["after_sha256"])

    def test_cleanup_register_is_append_only_from_exact_base(self):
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

    def test_sequential_reader_field_edits_can_keep_the_same_body_sha(self):
        rows = [
            row for row in self.register["reader_copy_cleanups"]
            if row.get("id") == "TW-02-033" and row.get("transform") == "reader_copy_cleanup_v6"
        ]
        self.assertEqual(len(rows), 2)
        self.assertEqual({row["before_sha256"] for row in rows}, {rows[0]["after_sha256"]})
        self.assertEqual({row["after_sha256"] for row in rows}, {rows[0]["after_sha256"]})
        self.assertEqual(len({audit._reader_copy_cleanup_version_token(row) for row in rows}), 2)
        self.assertNotEqual(rows[0]["after_reader_sha256"], rows[1]["after_reader_sha256"])
        self.assertEqual(
            audit._reader_copy_cleanup_version_token(rows[0]),
            audit._reader_copy_cleanup_version_token(dict(rows[0])),
        )

    def test_history_lookup_recovers_prior_reader_fields_when_body_sha_is_unchanged(self):
        base_runtime = json.loads(git_bytes(BASE_REVISION, "localization/tw-edition/runtime.json"))
        base_items = {item["id"]: item for item in base_runtime["items"]}
        for item_id in ("TW-02-033",):
            with self.subTest(item_id=item_id):
                prior = base_items[item_id]
                live = self.items[item_id]
                snapshot = json.loads(git_bytes(
                    "6f3c9eb42003739784c9817e442c8dcf784bb5f4", "localization/tw-edition/runtime.json"
                ))
                current = next(row for row in snapshot["items"] if row["id"] == item_id)
                audit.assert_preserved_or_rechecked(self, current, live)
                self.assertEqual(
                    hashlib.sha256(prior["body"].encode("utf-8")).hexdigest(),
                    hashlib.sha256(current["body"].encode("utf-8")).hexdigest(),
                )
                cleanup = audit._reader_copy_cleanup_for(
                    ROOT,
                    item_id,
                    hashlib.sha256(current["body"].encode("utf-8")).hexdigest(),
                    audit._reader_fields_sha256(current),
                )
                self.assertIsNotNone(cleanup)
                recovered = audit._pre_cleanup_reviewed_item(
                    ROOT,
                    current,
                    cleanup,
                    hashlib.sha256(prior["body"].encode("utf-8")).hexdigest(),
                    audit._reader_fields_sha256(prior),
                )
                self.assertEqual(recovered, prior)
                audit.assert_preserved_or_rechecked(self, prior, current)

    def test_history_lookup_recovers_reviewed_body_before_later_copy_edit(self):
        base_runtime = json.loads(git_bytes(BASE_REVISION, "localization/tw-edition/runtime.json"))
        prior = next(item for item in base_runtime["items"] if item["id"] == "TW-01-001")
        current = self.items["TW-01-001"]
        prior_sha = hashlib.sha256(prior["body"].encode("utf-8")).hexdigest()
        current_sha = hashlib.sha256(current["body"].encode("utf-8")).hexdigest()
        self.assertNotEqual(prior_sha, current_sha)
        cleanup = audit._reader_copy_cleanup_for(
            ROOT, current["id"], current_sha, audit._reader_fields_sha256(current)
        )
        self.assertIsNotNone(cleanup)
        recovered = audit._pre_cleanup_reviewed_item(
            ROOT,
            current,
            cleanup,
            prior_sha,
            audit._reader_fields_sha256(prior),
        )
        self.assertEqual(recovered, prior)
        audit.assert_preserved_or_rechecked(self, prior, current)

    def test_cleanup_lookup_does_not_match_after_hash_to_its_before_snapshot(self):
        item = self.items["TW-26-003"]
        body_sha = hashlib.sha256(item["body"].encode("utf-8")).hexdigest()
        active = audit._reader_copy_cleanup_for(
            ROOT, item["id"], body_sha, audit._reader_fields_sha256(item)
        )
        self.assertIsNotNone(active)
        previous = audit._reader_copy_cleanup_for(
            ROOT, item["id"], body_sha, active["before_reader_sha256"]
        )
        self.assertNotEqual(previous, active)

    def test_chapter_navigation_edits_are_exact(self):
        for relative, edits in SURFACE_EDITS.items():
            with self.subTest(path=relative):
                before = git_bytes(BASE_REVISION, relative).decode("utf-8")
                after = git_bytes(FOLLOWUP_OUTPUT_REVISION, relative).decode("utf-8")
                for old, new, count in edits:
                    self.assertEqual(before.count(old), count)
                    before = before.replace(old, new)
                self.assertEqual(after, before)

    def test_selfcheck_questions_address_reader_actions(self):
        for item_id in (f"TW-26-{number:03d}" for number in (3, 5, 6, 7, 8, 9, 10, 11, 12, 13)):
            with self.subTest(item_id=item_id):
                question = self.items[item_id]["question"]
                self.assertNotIn("法域、適用對象、官方來源與時間條件", question)
                self.assertIn("？", question)

    def test_japanese_bathing_culture_and_research_remain_in_reader_copy(self):
        item = self.items["TW-02-036"]
        self.assertIn("日本泡澡文化與健康研究", item["body"])
        self.assertIn("日本JAGES前瞻性世代研究", item["body"])
        self.assertIn("另一項日本世代研究", item["body"])
        self.assertIn("不是死亡或壽命", item["body"])
        self.assertTrue(any("泡澡文化與健康" in line for line in
                            (ROOT / "locales/zh-TW/book/ch02/README.md").read_text().splitlines()))


if __name__ == "__main__":
    unittest.main()
