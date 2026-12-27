"""Regression coverage for the December reader-copy and recheck batches."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
import retroactive_audit as audit
from recheck_history_assertions import (
    _assert_copy_sha_sequence,
    assert_historical_recheck_record,
)
from reader_copy_test_support import assert_body_version_matches_review_or_cleanup


ROOT = Path(__file__).resolve().parents[3]
BASE_REVISION = "d84b331656cd4a22a7797bc94bafec42ebc99028"
RECHECK_DATE = "2026-12-05"

EXPECTED_EDITS = {
    "TW-01-008": [
        ("question", "我瞭解成人預防保健資格、血糖異常後複查流程與症狀急症不受公費年齡限制嗎？",
         "我是否清楚成人預防保健的資格與血糖異常後的複查流程，也知道出現疑似急症時應立即就醫，不必等到符合公費健檢資格？", 1),
    ],
    "TW-01-018": [
        ("body", "適用在臺灣有子宮頸、需要了解一般公費篩檢的女性。",
         "適用於在臺灣有子宮頸、需要了解一般公費篩檢的女性。", 1),
    ],
    "TW-01-022": [
        ("title", "成人肺炎鏈球菌疫苗依2026年新制及接種史安排，不沿用舊兩劑口訣",
         "成人肺炎鏈球菌疫苗依2026年新制及接種史安排，不再套用舊的兩劑接種方式", 1),
        ("question", "我已理解「成人肺炎鏈球菌疫苗依2026年新制及接種史安排，不沿用舊兩劑口訣」的臺灣適用資格、費用與風險嗎？",
         "我已理解「成人肺炎鏈球菌疫苗依2026年新制及接種史安排，不再套用舊的兩劑接種方式」的臺灣適用資格、費用與風險嗎？", 1),
        ("body", "# 成人肺炎鏈球菌疫苗依2026年新制及接種史安排，不沿用舊兩劑口訣",
         "# 成人肺炎鏈球菌疫苗依2026年新制及接種史安排，不再套用舊的兩劑接種方式", 1),
    ],
    "TW-01-032": [
        ("title", "危機時找可信任的人一起接上協助，預先留下安全與後續就醫安排",
         "危機時找可信任的人陪同尋求協助，預先留下安全與後續就醫安排", 1),
        ("question", "我已理解「危機時找可信任的人一起接上協助，預先留下安全與後續就醫安排」的臺灣適用情境、處理步驟、時效及來源限制嗎？",
         "我已理解「危機時找可信任的人陪同尋求協助，預先留下安全與後續就醫安排」的臺灣適用情境、處理步驟、時效及來源限制嗎？", 1),
        ("body", "# 危機時找可信任的人一起接上協助，預先留下安全與後續就醫安排",
         "# 危機時找可信任的人陪同尋求協助，預先留下安全與後續就醫安排", 1),
    ],
    "TW-01-037": [
        ("title", "賭到借錢或影響生活先停止加碼，找成癮門診與債務協助",
         "賭博影響生活或需要借錢時，先停止下注並尋求協助", 1),
        ("question", "我已理解「賭到借錢或影響生活先停止加碼，找成癮門診與債務協助」的適用限制與臺灣求助方式嗎？",
         "我已理解「賭博影響生活或需要借錢時，先停止下注並尋求協助」的適用限制與臺灣求助方式嗎？", 1),
        ("body", "# 賭到借錢或影響生活先停止加碼，找成癮門診與債務協助",
         "# 賭博影響生活或需要借錢時，先停止下注並尋求協助", 1),
    ],
    "TW-05-010": [
        ("title", "教孩子遇付款、帳號與驗證碼要求先停下找大人",
         "教孩子遇到付款、帳號或驗證碼要求時，先停下來找大人", 1),
        ("body", "# 教孩子遇付款、帳號與驗證碼要求先停下找大人",
         "# 教孩子遇到付款、帳號或驗證碼要求時，先停下來找大人", 1),
    ],
    "TW-07-009": [
        ("question", "已查自己及眷屬的健保接續，分清投保、欠費、分期與貸款，不只收到繳費通知就以為辦完嗎？",
         "我是否已確認自己及眷屬的健保投保接續，分清欠費、分期與貸款，並確認繳費通知列出的事項已辦妥？", 1),
    ],
    "TW-07-010": [
        ("question", "已取得健保、自費及生活支出的分項清單，確認重大傷病免部分負擔的範圍與各路申請進度嗎？",
         "我是否已取得健保、自費及生活支出的分項清單，並確認重大傷病免部分負擔的範圍與各項申請進度？", 1),
        ("body", "各路申請可分別準備", "不同項目可以分別準備", 1),
    ],
    "TW-16-002": [
        ("title", "慢箋領藥與跨縣市長療程，先確認調劑和接續安排",
         "慢箋領藥與跨縣市長期療程，先確認調劑和接續安排", 1),
        ("question", "我已瞭解「慢箋領藥與跨縣市長療程，先確認調劑和接續安排」的個別適用條件、就醫費用、風險與來源限制嗎？",
         "我已瞭解「慢箋領藥與跨縣市長期療程，先確認調劑和接續安排」的個別適用條件、就醫費用、風險與來源限制嗎？", 1),
        ("body", "# 慢箋領藥與跨縣市長療程，先確認調劑和接續安排",
         "# 慢箋領藥與跨縣市長期療程，先確認調劑和接續安排", 1),
        ("body", "本文專講慢箋調劑與長療程接續。",
         "本文專講慢箋調劑與長期療程接續。", 1),
    ],
    "TW-16-010": [
        ("title", "痛風患者減少酒與高普林暴食，飲食不能代替必要藥物",
         "痛風患者減少飲酒，避免一次大量攝取高普林食物；飲食不能代替必要藥物", 1),
        ("question", "我已瞭解「痛風患者減少酒與高普林暴食，飲食不能代替必要藥物」的個別適用條件、就醫費用、風險與來源限制嗎？",
         "我已瞭解「痛風患者減少飲酒，避免一次大量攝取高普林食物；飲食不能代替必要藥物」的個別適用條件、就醫費用、風險與來源限制嗎？", 1),
        ("body", "# 痛風患者減少酒與高普林暴食，飲食不能代替必要藥物",
         "# 痛風患者減少飲酒，避免一次大量攝取高普林食物；飲食不能代替必要藥物", 1),
    ],
    "TW-17-005": [
        ("title", "退休住宅、住宿長照與投資分開看，預付款和保證金先核對",
         "退休住宅、住宿式長照與投資分開看，預付款和保證金先核對", 1),
        ("question", "我已理解「退休住宅、住宿長照與投資分開看，預付款和保證金先核對」的臺灣適用對象、費用、來源與例外嗎？",
         "我已理解「退休住宅、住宿式長照與投資分開看，預付款和保證金先核對」的臺灣適用對象、費用、來源與例外嗎？", 1),
        ("body", "# 退休住宅、住宿長照與投資分開看，預付款和保證金先核對",
         "# 退休住宅、住宿式長照與投資分開看，預付款和保證金先核對", 1),
    ],
    "TW-19-004": [
        ("title", "資遣費拆分新舊年資，以平均工資而非只用本薪計算",
         "資遣費先確認終止事由，再按新舊制年資與平均工資計算", 1),
        ("question", "我已瞭解「資遣費拆分新舊年資，以平均工資而非只用本薪計算」的適用條件、做法、來源與限制。",
         "我已瞭解「資遣費先確認終止事由，再按新舊制年資與平均工資計算」的適用條件、做法、來源與限制。", 1),
    ],
    "TW-25-002": [
        ("body", "也不由禮儀公司代替適格單位判定死因。",
         "也不要由禮儀公司代替適格單位判定死因。", 1),
    ],
    "TW-26-006": [
        ("title", "投稿留言遇到侵害，先保護當事人再分流處理",
         "投稿或留言遭侵害時，先保護當事人再分流處理", 1),
        ("body", "# 投稿留言遇到侵害，先保護當事人再分流處理",
         "# 投稿或留言遭侵害時，先保護當事人再分流處理", 1),
    ],
    "TW-34-002": [
        ("body", "不是為了把體溫一定降到正常。",
         "不是一定要把體溫降到正常。", 1),
    ],
}

EXPECTED_SURFACE_EDITS = {
    "locales/zh-TW/book/ch01/README.md": [
        ("胃鏡依症狀、家族史與胃黏膜風險評估，HP公費檢測不是人人胃鏡普篩",
         "公費幽門螺旋桿菌（HP）檢測不是胃鏡；胃鏡依症狀與個人風險評估", 1),
        ("成人肺炎鏈球菌疫苗依2026年新制及接種史安排，不沿用舊兩劑口訣",
         "成人肺炎鏈球菌疫苗依2026年新制及接種史安排，不再套用舊的兩劑接種方式", 1),
        ("危機時找可信任的人一起接上協助，預先留下安全與後續就醫安排",
         "危機時找可信任的人陪同尋求協助，預先留下安全與後續就醫安排", 1),
        ("賭到借錢或影響生活先停止加碼，找成癮門診與債務協助",
         "賭博影響生活或需要借錢時，先停止下注並尋求協助", 1),
        ("65歲以上女性與高風險者評估DXA，骨鬆篩檢和健保給付分開看",
         "依臺灣骨鬆共識評估DXA，檢查建議與健保給付分開確認", 1),
        ("手持砂輪機作業先核對配件、護罩與粉塵控制，勿改裝鋸齒片",
         "手持砂輪機依機型核對配件、護罩與粉塵控制，未受訓先停工", 1),
        ("流感疫苗依2026當季資格預約，長者與慢性病患者優先確認",
         "流感疫苗依當季資格安排，長者與慢性病患者先確認", 1),
    ],
    "locales/zh-TW/book/ch07/README.md": [
        ("今晚無處可住時，先說明所在位置與風險，再由所在地縣市政府社會局（處）評估安置",
         "今晚無處可住時，先確保安全並聯絡所在地縣市政府社會局（處）", 1),
        ("身心障礙支持按需求分項申請，輔具先評估核定再購買",
         "身心障礙支持依需求分項申請，輔具先確認評估與核准流程", 1),
        ("求職以可調整的紀錄與回饋推進，不以大量投件當成唯一成果",
         "找工作別只顧著投履歷，記下進度再調整方向", 1),
    ],
    "locales/zh-TW/book/ch13/README.md": [
        ("成人或一歲以上孩子嚴重哽塞，立即119並依臺灣消防急救法處置",
         "成人與一歲以上兒童嚴重哽塞，先打119並交替拍背、腹部推擠", 1),
        ("熱衰竭清醒且能吞嚥才少量補水，重症優先降溫與119",
         "高溫不適先移到陰涼處；意識改變立即降溫並撥119", 1),
        ("一歲以下嬰兒嚴重哽塞，五次拍背與五次胸部衝擊並撥119",
         "未滿一歲嬰兒嚴重哽塞：五次拍背、五次胸部推擠，立刻打119", 1),
    ],
    "locales/zh-TW/book/ch05/README.md": [
        ("教孩子遇付款、帳號與驗證碼要求先停下找大人",
         "教孩子遇到付款、帳號或驗證碼要求時，先停下來找大人", 1),
    ],
    "locales/zh-TW/book/ch16/README.md": [
        ("慢箋領藥與跨縣市長療程，先確認調劑和接續安排",
         "慢箋領藥與跨縣市長期療程，先確認調劑和接續安排", 1),
        ("痛風患者減少酒與高普林暴食，飲食不能代替必要藥物",
         "痛風患者減少飲酒，避免一次大量攝取高普林食物；飲食不能代替必要藥物", 1),
    ],
    "locales/zh-TW/book/ch17/README.md": [
        ("退休住宅、住宿長照與投資分開看，預付款和保證金先核對",
         "退休住宅、住宿式長照與投資分開看，預付款和保證金先核對", 1),
    ],
    "locales/zh-TW/book/ch19/README.md": [
        ("資遣費拆分新舊年資，以平均工資而非只用本薪計算",
         "資遣費先確認終止事由，再按新舊制年資與平均工資計算", 1),
        ("換工作或搬縣市先接續健保與提繳，不付跨省年資轉移費",
         "換工作時分開核對勞保、就保、健保與勞退", 1),
    ],
    "locales/zh-TW/book/ch25/README.md": [
        ("死亡證明先核對內容與用途，不保證一日核發或只需一份",
         "核對死亡證明用途，並在法定期限內辦死亡登記", 1),
    ],
}


def load_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


class ReaderCopyRecheck20261205Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = load_json("localization/tw-edition/runtime.json")
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.register = load_json("localization/retroactive-review-register-20261019.json")
        cls.sources = {source["id"] for source in cls.runtime["sources"]}

    def test_copy_edits_replay_from_base_and_preserve_reviewed_content(self):
        base_runtime = json.loads(git_bytes(BASE_REVISION, "localization/tw-edition/runtime.json"))
        base_items = {item["id"]: item for item in base_runtime["items"]}
        base_register = json.loads(git_bytes(
            BASE_REVISION, "localization/retroactive-review-register-20261019.json"
        ))
        base_cleanups = base_register["reader_copy_cleanups"]
        current_cleanups = self.register["reader_copy_cleanups"]
        rows = [
            row for row in current_cleanups
            if git_history.rewritten_revision(row.get("prior_revision")) == BASE_REVISION
            and row.get("transform") == "reader_copy_cleanup_v6"
        ]
        self.assertEqual([row["id"] for row in rows], sorted(EXPECTED_EDITS))
        self.assertEqual(current_cleanups[:len(base_cleanups)], base_cleanups)
        self.assertEqual(
            current_cleanups[len(base_cleanups):len(base_cleanups) + len(rows)], rows
        )
        records = {row["id"]: row for row in rows}
        self.assertEqual(set(records), set(EXPECTED_EDITS))

        manifest = load_json("localization/manifest.json")
        base_manifest = json.loads(git_bytes(BASE_REVISION, "localization/manifest.json"))
        entries = {entry["id"]: entry for entry in manifest["entries"]}
        base_entries = {entry["id"]: entry for entry in base_manifest["entries"]}

        for item_id, edits in EXPECTED_EDITS.items():
            with self.subTest(item_id=item_id):
                before = base_items[item_id]
                current = self.items[item_id]
                record = records[item_id]
                expected = [
                    {"field": field, "from": old, "to": new, "occurrences": count}
                    for field, old, new, count in edits
                ]
                self.assertEqual(record["edits"], expected)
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
                self.assertEqual(historical_after["source_ids"], before["source_ids"])
                head = subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
                ).strip()
                revision_index = audit._history_register_revision_index(ROOT, head)
                cleanup_revision = revision_index.get(
                    audit._register_record_signature("reader_copy_cleanups", record)
                )
                self.assertIsNotNone(cleanup_revision, item_id)
                cleanup_manifest = json.loads(
                    git_bytes(cleanup_revision, "localization/manifest.json")
                )
                cleanup_entries = {
                    entry["id"]: entry for entry in cleanup_manifest["entries"]
                }
                self.assertEqual(cleanup_entries[item_id], base_entries[item_id])
                # Later substantive reviews may add sources and update the
                # current manifest. Preserve the cleanup snapshot separately,
                # while still requiring today's runtime and manifest to agree.
                current_source_urls = [
                    next(source["url"] for source in self.runtime["sources"]
                         if source["id"] == source_id)
                    for source_id in current["source_ids"]
                ]
                self.assertIn(
                    entries[item_id]["sources"],
                    [current["source_ids"], current_source_urls],
                )
                self.assertEqual(
                    (ROOT / current["target_path"]).read_text(encoding="utf-8"),
                    current["body"],
                )
                self.assertEqual(historical_after["title"], next(
                    (new for field, _, new, _ in edits if field == "title"),
                    before["title"],
                ))
                digest = sha256(historical_after["body"].encode("utf-8"))
                self.assertEqual(record["after_sha256"], digest)

    def test_ordered_copy_sha_chain_rejects_missing_or_reordered_edges(self):
        start, middle, end = "a" * 64, "b" * 64, "c" * 64
        _assert_copy_sha_sequence(self, "TW-TEST-001", [(start, middle), (middle, end)], start, end)
        with self.assertRaises(AssertionError):
            _assert_copy_sha_sequence(self, "TW-TEST-001", [(middle, end)], start, end)
        with self.assertRaises(AssertionError):
            _assert_copy_sha_sequence(self, "TW-TEST-001", [(middle, end), (start, middle)], start, end)

    def test_chapter_navigation_changes_replay_exactly_from_base(self):
        for path, edits in EXPECTED_SURFACE_EDITS.items():
            with self.subTest(path=path):
                expected = git_bytes(BASE_REVISION, path).decode("utf-8")
                for old, new, occurrences in edits:
                    self.assertEqual(expected.count(old), occurrences)
                    expected = expected.replace(old, new, occurrences)
                actual = (ROOT / path).read_text(encoding="utf-8")
                if path == "locales/zh-TW/book/ch05/README.md":
                    # Verify later additions against the published runtime before
                    # replaying the older navigation snapshot.
                    import re
                    runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text(encoding="utf-8"))
                    published = {item["id"]: item for item in runtime["items"]}
                    old_links = {line for line in expected.splitlines(keepends=True) if line.startswith("- [")}
                    live_links = [line for line in actual.splitlines(keepends=True) if line.startswith("- [")]
                    self.assertEqual(len(live_links), len(set(live_links)))
                    ids = []
                    for line in live_links:
                        match = re.fullmatch(r"- \[.+\]\((TW-05-\d{3})\.md\)\n", line)
                        self.assertIsNotNone(match, line)
                        item_id = match.group(1)
                        ids.append(item_id)
                        if line not in old_links:
                            self.assertIn(item_id, published)
                            self.assertEqual(line, f'- [{published[item_id]["title"]}]({item_id}.md)\n')
                            self.assertEqual(published[item_id]["target_path"], f"locales/zh-TW/book/ch05/{item_id}.md")
                            actual = actual.replace(line, "", 1)
                    self.assertEqual(ids, sorted(set(ids)))
                    # Sorting publications may also move historical links.
                    # Restore their original order using the snapshot itself.
                    lines = actual.splitlines(keepends=True)
                    old_lines = [line for line in expected.splitlines(keepends=True) if line.startswith("- [")]
                    live_lines = [line for line in lines if line.startswith("- [")]
                    self.assertCountEqual(live_lines, old_lines)
                    ordered = iter(old_lines)
                    actual = "".join(next(ordered) if line.startswith("- [") else line for line in lines)
                    actual = actual.replace("\n\n\n", "\n\n")
                self.assertEqual(actual, expected)

    def test_substantive_reviews_match_runtime_hashes_and_keep_expert_review_pending(self):
        base_register = json.loads(git_bytes(
            BASE_REVISION, "localization/retroactive-review-register-20261019.json"
        ))
        base_rows = base_register["substantive_rechecks"]
        rows = [
            row for row in self.register["substantive_rechecks"]
            if row.get("reviewed_at") == RECHECK_DATE
            and row.get("id") in {"TW-13-027", "TW-13-028", "TW-NAV-011"}
        ]
        self.assertEqual(
            {row["id"] for row in rows},
            {"TW-13-027", "TW-13-028", "TW-NAV-011"},
        )
        self.assertEqual(
            self.register["substantive_rechecks"][:len(base_rows)], base_rows
        )
        bundle_path = ROOT / "localization/tw-edition/sources/high-risk-reader-clarity-recheck-20261205.json"
        bundle_bytes = bundle_path.read_bytes()
        bundle_sha = sha256(bundle_bytes)
        bundle = json.loads(bundle_bytes)
        self.assertEqual(git_history.rewritten_revision(bundle["baseline_main_sha"]), BASE_REVISION)
        self.assertEqual(bundle["checked_at"], RECHECK_DATE)
        bundle_source_ids = {source[0] for source in bundle["sources"]}
        self.assertEqual(
            bundle_source_ids,
            {source_id for row in rows for source_id in row["new_source_ids"]},
        )
        self.assertEqual(
            set(bundle["reused_source_ids"]),
            {source_id for row in rows for source_id in row["source_records_reused"]},
        )

        base_runtime = json.loads(git_bytes(BASE_REVISION, "localization/tw-edition/runtime.json"))
        base_items = {item["id"]: item for item in base_runtime["items"]}
        for row in rows:
            with self.subTest(item_id=row["id"]):
                item = self.items[row["id"]]
                review = load_json(f"localization/reviews/{row['id']}.json")
                review_bytes = (ROOT / f"localization/reviews/{row['id']}.json").read_bytes()
                if row["id"] == "TW-13-027" and row.get("review_sha256") != sha256(review_bytes):
                    # Check the original review and bundle at the commit that
                    # recorded this row; later reviews have their own evidence.
                    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
                    revision = audit._history_register_revision_index(ROOT, head).get(
                        audit._register_record_signature("substantive_rechecks", row)
                    )
                    self.assertIsNotNone(revision)
                    review_bytes = git_bytes(revision, f"localization/reviews/{row['id']}.json")
                    self.assertEqual(sha256(review_bytes), row["review_sha256"])
                    review = json.loads(review_bytes)
                body_sha = sha256(item["body"].encode("utf-8"))
                prior_item = base_items[row["id"]]
                prior_review = json.loads(git_bytes(
                    BASE_REVISION, f"localization/reviews/{row['id']}.json"
                ))
                prior_review_bytes = git_bytes(
                    BASE_REVISION, f"localization/reviews/{row['id']}.json"
                )
                article = (ROOT / item["target_path"]).read_text(encoding="utf-8")
                self.assertEqual(article, item["body"])
                self.assertEqual(row["previous_body"], prior_item["body"])
                self.assertEqual(row["before_sha256"], sha256(prior_item["body"].encode("utf-8")))
                self.assertEqual(review["target_sha256"], row["after_sha256"] if row["id"] == "TW-13-027" else body_sha)
                if row["id"] in {"TW-13-027", "TW-NAV-011"}:
                    _historical_before, historical_reviewed = assert_historical_recheck_record(
                        self, row["id"], row
                    )
                    self.assertEqual(row["body"], historical_reviewed["body"])
                    self.assertEqual(
                        row["after_sha256"],
                        sha256(historical_reviewed["body"].encode("utf-8")),
                    )
                    assert_body_version_matches_review_or_cleanup(
                        self, row["id"], row["after_sha256"], body_sha
                    )
                    if row["id"] == "TW-NAV-011":
                        cleanup = review["reader_copy_cleanup"]
                        self.assertEqual(cleanup["after_sha256"], body_sha)
                        self.assertEqual(review["source_reviewed_sha256"], cleanup["before_sha256"])
                    else:
                        audit.assert_preserved_or_rechecked(self, historical_reviewed, item)
                else:
                    self.assertEqual(row["body"], item["body"])
                    self.assertEqual(row["after_sha256"], body_sha)
                    self.assertEqual(review["source_reviewed_sha256"], body_sha)
                    self.assertEqual(row["review_sha256"], sha256(review_bytes))
                self.assertEqual(row["prior_review_sha256"], sha256(prior_review_bytes))
                self.assertEqual(row["source_bundle_sha256"], bundle_sha)
                self.assertEqual(review["source_bundle_sha256"], bundle_sha)
                self.assertEqual(review["professional_review"]["status"], "pending")
                self.assertTrue(review["professional_review"]["required"])
                self.assertEqual(set(row["source_ids"]), set(review["source_ids"]))
                self.assertTrue(set(row["source_ids"]).issubset(self.sources))
                self.assertTrue(set(row["new_source_ids"]).issubset(bundle_source_ids))
                self.assertEqual(
                    set(row["source_ids"]),
                    set(row["new_source_ids"])
                    | set(row["updated_source_ids"])
                    | set(row["source_records_reused"]),
                )
                if row["id"] in {"TW-13-027", "TW-13-028"}:
                    self.assertIn("確認手機、目前使用的SIM卡與設定能否撥打112", item["body"])
                    self.assertNotIn("CSFB", item["body"])
                    self.assertIn("收訊良好時也先打119", item["body"])
                elif row["id"] == "TW-NAV-011":
                    body = item["body"]
                    positions = [
                        body.index("消除危害"),
                        body.index("危害較低的作業方式"),
                        body.index("工程控制"),
                        body.index("管理控制"),
                        body.index("個人防護具"),
                    ]
                    self.assertEqual(positions, sorted(positions))


if __name__ == "__main__":
    unittest.main()
