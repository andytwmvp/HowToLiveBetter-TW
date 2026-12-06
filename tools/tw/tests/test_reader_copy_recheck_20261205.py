"""Regression coverage for the December reader-copy and recheck batches."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import retroactive_audit as audit
from recheck_history_assertions import _assert_copy_sha_sequence


ROOT = Path(__file__).resolve().parents[3]
BASE_REVISION = "ca2edffc1137a8d55ceaca92eb94ff945924606f"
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
    return subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=ROOT)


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
            if row.get("prior_revision") == BASE_REVISION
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
                self.assertTrue(audit.documented_reader_item_cleanup(before, current, record))
                audit.validate_reader_copy_cleanup_history(ROOT, record, current)
                self.assertEqual(before["source_ids"], current["source_ids"])
                self.assertEqual(entries[item_id], base_entries[item_id])
                self.assertEqual(
                    (ROOT / current["target_path"]).read_text(encoding="utf-8"),
                    current["body"],
                )
                self.assertEqual(current["title"], next(
                    (new for field, _, new, _ in edits if field == "title"),
                    before["title"],
                ))
                digest = sha256(current["body"].encode("utf-8"))
                self.assertEqual(record["after_sha256"], digest)
                review = load_json(f"localization/reviews/{item_id}.json")
                self.assertEqual(review["target_sha256"], digest)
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
                prior_review = json.loads(git_bytes(
                    BASE_REVISION, f"localization/reviews/{item_id}.json"
                ))
                expected_review = dict(prior_review)
                expected_review["target_sha256"] = record["after_sha256"]
                expected_review["source_reviewed_sha256"] = record["before_sha256"]
                expected_review["reader_copy_cleanup"] = review["reader_copy_cleanup"]
                self.assertEqual(review, expected_review)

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
                self.assertEqual((ROOT / path).read_text(encoding="utf-8"), expected)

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
        self.assertEqual(bundle["baseline_main_sha"], BASE_REVISION)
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
                self.assertEqual(row["body"], item["body"])
                self.assertEqual(row["before_sha256"], sha256(prior_item["body"].encode("utf-8")))
                self.assertEqual(row["after_sha256"], body_sha)
                self.assertEqual(review["target_sha256"], body_sha)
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
