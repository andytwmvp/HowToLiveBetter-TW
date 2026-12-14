import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
import retroactive_audit as audit


ROOT = Path(__file__).resolve().parents[3]
BASE_REVISION = "313379f208c550ba82092481da1941f5aa4b1c33"
# The following phase's base pins the completed 2026-12-03 reader surfaces.
# Later commits may change those files, so historical checks must use this ref.
FOLLOWUP_REVISION = "4ceb78d35988a9034d21fbf60a4c621041ef0662"
EXPECTED_EDITS = {
    "TW-05-006": [
        ("body", "案件件數", "案件數", 1),
        ("limits", "案件件數", "案件數", 1),
        ("limits", "。；", "；", 2),
    ],
    "TW-01-020": [
        ("title", "流感疫苗依當季資格安排，長者與慢性病者先確認", "流感疫苗依當季資格安排，長者與慢性病患者先確認", 1),
        ("body", "# 流感疫苗依當季資格安排，長者與慢性病者先確認", "# 流感疫苗依當季資格安排，長者與慢性病患者先確認", 1),
    ],
    "TW-01-029": [
        ("title", "改善生活型態與三高管理支持性功能健康，持續困擾仍要就醫", "管理三高並改善生活型態，性功能困擾持續應就醫", 1),
        ("body", "# 改善生活型態與三高管理支持性功能健康，持續困擾仍要就醫", "# 管理三高並改善生活型態，性功能困擾持續應就醫", 1),
    ],
    "TW-02-032": [
        ("title", "成人BMI以台灣標準作參考，不能單獨診斷健康", "成人BMI可參考台灣標準，但不能單獨判斷健康狀況", 1),
        ("body", "# 成人BMI以台灣標準作參考，不能單獨診斷健康", "# 成人BMI可參考台灣標準，但不能單獨判斷健康狀況", 1),
    ],
    "TW-02-044": [("limits", "。；", "；", 4)],
    "TW-02-033": [("limits", "。；", "；", 3)],
    "TW-05-010": [("limits", "。；", "；", 2)],
    "TW-05-022": [("limits", "。；", "；", 2)],
    "TW-05-042": [("limits", "。；", "；", 2)],
    "TW-13-012": [
        (
            "title",
            "大量出血先撥119直接加壓，四肢危險出血才評估止血帶",
            "大量出血先打119並持續加壓；四肢危及生命且加壓無效時，評估使用止血帶",
            1,
        ),
        (
            "body",
            "# 大量出血先打119並持續加壓：手腳嚴重出血才使用止血帶",
            "# 大量出血先打119並持續加壓；四肢危及生命且加壓無效時，評估使用止血帶",
            1,
        ),
    ],
    "TW-13-027": [
        (
            "title",
            "臺灣山區迷路或車困：先移到安全處、撥119並回報座標",
            "臺灣山區迷路或車輛受困：先移到安全處、撥119並回報座標",
            1,
        ),
    ],
    "TW-16-008": [
        (
            "title",
            "腎結石預防重點是尿量，喝水及限鹽須按心腎功能調整",
            "腎結石患者若發燒、尿不出來或持續嘔吐，應立即到急診；預防復發飲水量依心腎狀況調整",
            1,
        ),
        (
            "body",
            "# 腎結石可能復發；發燒腰痛或尿不出來要立即就醫",
            "# 腎結石患者若發燒、尿不出來或持續嘔吐，應立即到急診；預防復發飲水量依心腎狀況調整",
            1,
        ),
    ],
    "TW-19-001": [
        (
            "title",
            "加班費按工作日類型與實際工時核對，不套用外國倍率",
            "加班費依工作日別與實際工時核對，先留證再求助",
            1,
        ),
    ],
    "TW-24-013": [
        (
            "title",
            "遇到缺藥或藥效疑慮，先找醫師、藥師評估替代方案",
            "嚴重藥物過敏打119或到急診；缺藥先聯絡原院所和藥局，不自行換藥",
            1,
        ),
        (
            "body",
            "# 遇到缺藥先聯絡原院所和藥局，不自行換藥",
            "# 嚴重藥物過敏打119或到急診；缺藥先聯絡原院所和藥局，不自行換藥",
            1,
        ),
    ],
    "TW-07-004": [
        ("title", "今晚無處可住時，先處理安全並聯絡所在地社政", "今晚無處可住時，先確保安全並聯絡所在地縣市政府社會局（處）", 1),
        ("body", "# 今晚無處可住時，先處理安全並聯絡所在地社政", "# 今晚無處可住時，先確保安全並聯絡所在地縣市政府社會局（處）", 1),
        ("body", "所在地社會局處", "所在地縣市政府社會局（處）", 1),
    ],
    "TW-07-007": [
        ("title", "低收與中低收按家庭收入財產核算，失業不一定直接算零收入", "低收入戶與中低收入戶依家庭應計算人口、收入及財產認定，失業不一定算零收入", 1),
        ("body", "# 低收與中低收依家庭、收入和財產認定，失業不一定算零收入", "# 低收入戶與中低收入戶依家庭應計算人口、收入及財產認定，失業不一定算零收入", 1),
        ("body", "第5條規範家庭應計人口", "第5條規範家庭應計算人口", 1),
    ],
    "TW-13-044": [("body", "；此處核對文字，沒有宣稱已觀看完整影片。", "。", 1)],
    "TW-14-001": [("body", "案件件數", "案件數", 1)],
    "TW-14-003": [("body", "事件件數", "事件數", 1)],
    "TW-14-006": [("body", "案件件數", "案件數", 1)],
    "TW-19-005": [
        ("title", "預告工資補不足的曆日數，不是一律再給一個月", "預告期間不足時，按不足日數計給預告工資", 1),
        ("body", "# 預告工資補不足的曆日數，不是一律再給一個月", "# 預告期間不足時，按不足日數計給預告工資", 1),
        ("question", "我已瞭解「預告工資補不足的曆日數，不是一律再給一個月」的適用條件、做法、來源與限制。", "我是否已核對法定預告期間、實際預告天數與不足部分的工資？", 1),
    ],
    "TW-19-008": [
        (
            "body",
            "向工作地地方勞工行政主管機關詢問調解、申訴或後續取證方式",
            "向工作所在地的縣市政府勞工主管機關詢問調解、申訴或後續取證方式",
            1,
        )
    ],
    "TW-25-001": [
        (
            "body",
            "沒有反應、似乎不正常喘氣或自己不能確認狀況",
            "沒有反應、呼吸不正常或無法確認是否有正常呼吸",
            1,
        ),
        ("body", "可疑非病死", "可疑為非病死", 2),
    ],
    "TW-25-003": [("body", "冰存起迄", "冰存起訖時間", 1)],
    "TW-25-007": [
        (
            "title",
            "不明加價先對契約留證，申訴處理期限不是退款保證",
            "遇到不明加價，先核對契約並保留證據；申訴處理期限不等於退款保證",
            1,
        ),
        (
            "body",
            "# 不明加價先對契約留證，申訴處理期限不是退款保證",
            "# 遇到不明加價，先核對契約並保留證據；申訴處理期限不等於退款保證",
            1,
        ),
    ],
    "TW-26-002": [
        (
            "title",
            "網站收費前，核對商業、稅籍及特定業務要求",
            "網站收費前，確認公司或商業登記、稅籍及特定業務規範",
            1,
        ),
        (
            "body",
            "# 網站收費前，核對商業、稅籍及特定業務要求",
            "# 網站收費前，確認公司或商業登記、稅籍及特定業務規範",
            1,
        ),
        ("question", "已核對「網站收費前，核對商業、稅籍及特定業務要求」的法域、適用對象、官方來源與時間條件嗎？", "我是否依實際交易流程，分別確認公司或商業登記、稅籍及特定業務規範？", 1),
    ],
    "TW-34-001": [
        (
            "title",
            "感冒藥、止痛藥併用前，先確認乙醯胺酚沒有重複",
            "感冒藥、止痛藥併用前，先確認是否重複服用含乙醯胺酚的藥品",
            1,
        ),
        (
            "body",
            "# 感冒藥、止痛藥併用前，先確認乙醯胺酚沒有重複",
            "# 感冒藥、止痛藥併用前，先確認是否重複服用含乙醯胺酚的藥品",
            1,
        ),
    ],
    "TW-34-002": [
        (
            "title",
            "孩子發燒用藥依藥袋與標示給，液體使用專用量具",
            "孩子發燒時，依藥袋與產品標示給藥；液體藥使用專用量具",
            1,
        ),
        (
            "body",
            "# 孩子發燒用藥依藥袋與標示給，液體使用專用量具",
            "# 孩子發燒時，依藥袋與產品標示給藥；液體藥使用專用量具",
            1,
        ),
    ],
    "TW-34-012": [
        (
            "title",
            "服用可能嗜睡的抗過敏藥時，先確認能否安全駕駛或操作設備",
            "服用可能使人嗜睡的抗過敏藥時，先確認能否安全駕駛或操作設備",
            1,
        ),
        (
            "body",
            "# 服用可能嗜睡的抗過敏藥時，先確認能否安全駕駛或操作設備",
            "# 服用可能使人嗜睡的抗過敏藥時，先確認能否安全駕駛或操作設備",
            1,
        ),
        ("question", "我服用可能嗜睡的抗過敏或感冒藥時，是否先確認當下狀況，再決定能否駕駛或操作設備？", "服用可能使人嗜睡的抗過敏藥或感冒藥時，我是否先確認自己當下的狀況，再決定能否安全駕駛或操作設備？", 1),
    ],
}


README_EXPECTATIONS = {
    "locales/zh-TW/book/ch01/README.md": (
        "流感疫苗依當季資格安排，長者與慢性病患者先確認",
        "管理三高並改善生活型態，性功能困擾持續應就醫",
    ),
    "locales/zh-TW/book/ch02/README.md": "成人BMI可參考台灣標準，但不能單獨判斷健康狀況",
    "locales/zh-TW/book/ch07/README.md": (
        "今晚無處可住時，先確保安全並聯絡所在地縣市政府社會局（處）",
        "低收入戶與中低收入戶依家庭應計算人口、收入及財產認定，失業不一定算零收入",
    ),
    "locales/zh-TW/book/ch13/README.md": "大量出血先打119並持續加壓；四肢危及生命且加壓無效時，評估使用止血帶",
    "locales/zh-TW/book/ch16/README.md": "腎結石患者若發燒、尿不出來或持續嘔吐，應立即到急診；預防復發飲水量依心腎狀況調整",
    "locales/zh-TW/book/ch24/README.md": "處方藥暫時領不到時，先聯絡藥局和原處方院所",
    "locales/zh-TW/book/ch19/README.md": "預告期間不足時，按不足日數計給預告工資",
    "locales/zh-TW/book/ch25/README.md": "遇到不明加價，先核對契約並保留證據；申訴處理期限不等於退款保證",
    "locales/zh-TW/book/ch26/README.md": "網站收費前，確認公司或商業登記、稅籍及特定業務規範",
    "locales/zh-TW/book/ch34/README.md": (
        "感冒藥、止痛藥併用前，先確認是否重複服用含乙醯胺酚的藥品",
        "孩子發燒時，依藥袋與產品標示給藥；液體藥使用專用量具",
        "服用可能使人嗜睡的抗過敏藥時，先確認能否安全駕駛或操作設備",
    ),
}


def load_json(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


class ReaderLanguageCorrectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = load_json("localization/tw-edition/runtime.json")
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.manifest = load_json("localization/manifest.json")
        cls.register = load_json("localization/retroactive-review-register-20261019.json")
        cls.records = [
            record for record in cls.register["reader_copy_cleanups"]
            if record.get("transform") == "reader_copy_cleanup_v6"
            and git_history.rewritten_revision(record.get("prior_revision")) == BASE_REVISION
        ]

    def test_exact_field_edits_preserve_history_and_runtime_contracts(self):
        self.assertEqual({record["id"] for record in self.records}, set(EXPECTED_EDITS))
        self.assertEqual(len(self.records), len(EXPECTED_EDITS))
        for record in self.records:
            item_id = record["id"]
            self.assertEqual(git_history.rewritten_revision(record["prior_revision"]), BASE_REVISION)
            self.assertEqual(
                record["edits"],
                [
                    {"field": field, "from": old, "to": new, "occurrences": count}
                    for field, old, new, count in EXPECTED_EDITS[item_id]
                ],
            )
            current = self.items[item_id]
            prior_runtime = audit._git_json(
                ROOT, BASE_REVISION, "localization/tw-edition/runtime.json"
            )
            prior = next(item for item in prior_runtime["items"] if item["id"] == item_id)
            historical = [
                (old, new, edge_record)
                for old, new, edge_record in audit._historical_reader_copy_edges(ROOT, item_id)
                if edge_record == record
            ]
            self.assertEqual(len(historical), 1)
            historical_prior, historical_current, _ = historical[0]
            self.assertEqual(historical_prior, prior)
            self.assertTrue(
                audit.documented_reader_item_cleanup(
                    historical_prior, historical_current, record
                )
            )
            self.assertEqual(
                hashlib.sha256(historical_current["body"].encode("utf-8")).hexdigest(),
                record["after_sha256"],
            )
            self.assertEqual(
                audit._reader_fields_sha256(historical_current),
                record["after_reader_sha256"],
            )
            self.assertEqual(
                (ROOT / current["target_path"]).read_text(encoding="utf-8"),
                current["body"],
            )
            self.assertEqual(
                hashlib.sha256(current["body"].encode("utf-8")).hexdigest(),
                load_json(f"localization/reviews/{item_id}.json")["target_sha256"],
            )
            if any(field == "title" for field, *_ in EXPECTED_EDITS[item_id]):
                self.assertIn(f"# {current['title']}", current["body"])

    def test_correction_log_is_append_only(self):
        prior = audit._git_json(
            ROOT, BASE_REVISION, "localization/retroactive-review-register-20261019.json"
        )
        old_rows = prior["reader_copy_cleanups"]
        new_rows = self.register["reader_copy_cleanups"]
        self.assertEqual(new_rows[:len(old_rows)], old_rows)
        self.assertEqual(len(self.records), len(EXPECTED_EDITS))
        # This phase's records must immediately follow its base snapshot; later
        # phases may append further rows without invalidating this history.
        self.assertEqual(
            new_rows[len(old_rows):len(old_rows) + len(self.records)],
            self.records,
        )

    def test_legal_term_corrections_are_substantive_rechecks(self):
        records = [
            record for record in self.register["substantive_rechecks"]
            if git_history.rewritten_revision(record.get("prior_revision")) == BASE_REVISION
            and record.get("id") in {"TW-14-008", "TW-25-011"}
        ]
        self.assertEqual({record["id"] for record in records}, {"TW-14-008", "TW-25-011"})
        cleanup_ids = {
            record["id"] for record in self.register["reader_copy_cleanups"]
            if record.get("transform") == "reader_copy_cleanup_v6"
            and git_history.rewritten_revision(record.get("prior_revision")) == BASE_REVISION
        }
        self.assertNotIn("TW-14-008", cleanup_ids)
        self.assertNotIn("TW-25-011", cleanup_ids)
        for record in records:
            item = self.items[record["id"]]
            entry = next(
                row for row in self.manifest["entries"]
                if row["id"] == record["id"]
            )
            self.assertEqual(record["status"], "ai_source_rechecked_professional_pending")
            self.assertEqual(entry["verified_at"], record["reviewed_at"])
            self.assertEqual(item["reviewed_at"], record["reviewed_at"])
            self.assertEqual(record["after_sha256"], hashlib.sha256(item["body"].encode()).hexdigest())
            self.assertEqual(record["source_reviewed_sha256"], record["after_sha256"])
            self.assertEqual(record["source_ids"], item["source_ids"])
            self.assertTrue(record["source_checks"])
            self.assertTrue(record["legal_temporal_checks"])
            self.assertTrue(record["statistics_assessed"])
            self.assertFalse(record["professional_review"]["obtained"])
            self.assertEqual(record["professional_review"]["status"], "pending")
            audit.validate_recheck_history(ROOT, record, item)

        waiver = next(record for record in records if record["id"] == "TW-25-011")
        notice = next(check for check in waiver["source_checks"] if "flno=1174" in check["url"])
        self.assertIn("未將通知期限寫成", notice["supporting_passage"])
        self.assertIn("通知因拋棄而應繼承", waiver["changes"])
        pdpa = next(record for record in records if record["id"] == "TW-14-008")
        self.assertIn("准駁決定期限", pdpa["changes"])
        self.assertIn("無法直接開啟", pdpa["unresolved_questions"][0])

    def test_exact_field_transform_rejects_unapproved_fields_and_wrong_counts(self):
        old = {"id": "TW-TEST", "title": "安全標題", "body": "原句", "review_status": "source_checked"}
        with self.assertRaises(ValueError):
            audit.apply_reader_copy_field_edits(
                old,
                {"edits": [{"field": "review_status", "from": "source_checked", "to": "verified", "occurrences": 1}]},
            )
        with self.assertRaises(ValueError):
            audit.apply_reader_copy_field_edits(
                old,
                {"edits": [{"field": "body", "from": "原句", "to": "新句", "occurrences": 2}]},
            )

    def test_cleanup_lookup_disambiguates_reader_metadata_with_same_body_hash(self):
        with tempfile.TemporaryDirectory(prefix="reader-cleanup-lookup-test-") as folder:
            root = Path(folder)
            (root / "localization/reviews").mkdir(parents=True)
            first = {
                "id": "TW-TEST", "after_sha256": "a" * 64,
                "after_reader_sha256": "b" * 64, "before_sha256": "c" * 64,
                "before_reader_sha256": "d" * 64,
                "transform": "reader_copy_cleanup_v6",
            }
            active = {
                **first,
                "after_reader_sha256": "e" * 64,
                "before_reader_sha256": "f" * 64,
            }
            (root / "localization/retroactive-review-register-20261019.json").write_text(
                json.dumps({"reader_copy_cleanups": [first, active]}), encoding="utf-8"
            )
            (root / "localization/reviews/TW-TEST.json").write_text(
                json.dumps({"reader_copy_cleanup": {
                    key: active[key] for key in (
                        "transform", "before_sha256", "after_sha256",
                        "before_reader_sha256", "after_reader_sha256",
                    )
                }}), encoding="utf-8"
            )
            cleanup = audit._reader_copy_cleanup_for(
                root, "TW-TEST", "a" * 64, "e" * 64
            )
            self.assertEqual(cleanup, active)

    def test_reader_chapter_readmes_show_corrected_titles(self):
        for relative, expected in README_EXPECTATIONS.items():
            content = (ROOT / relative).read_text(encoding="utf-8")
            values = (expected,) if isinstance(expected, str) else expected
            for value in values:
                self.assertIn(value, content, f"{relative}: {value}")

    def test_december_2026_ch24_title_remains_in_its_historical_snapshot(self):
        historical_readme = subprocess.check_output(
            ["git", "show", git_history.rewritten_git_object_spec(f"{FOLLOWUP_REVISION}:locales/zh-TW/book/ch24/README.md")],
            cwd=ROOT, text=True,
        )
        historical_runtime = json.loads(subprocess.check_output(
            ["git", "show", git_history.rewritten_git_object_spec(f"{FOLLOWUP_REVISION}:localization/tw-edition/runtime.json")],
            cwd=ROOT, text=True,
        ))
        historical_item = next(
            item for item in historical_runtime["items"] if item["id"] == "TW-24-013"
        )
        self.assertIn("嚴重藥物過敏打119或到急診；缺藥先聯絡原院所和藥局，不自行換藥", historical_readme)
        self.assertEqual(
            historical_item["title"],
            "嚴重藥物過敏打119或到急診；缺藥先聯絡原院所和藥局，不自行換藥",
        )

    def test_reader_surface_corrections_are_exact_and_versioned(self):
        evidence = load_json("localization/reader-surface-language-corrections-20261203.json")
        self.assertEqual(evidence["schema_version"], 1)
        self.assertEqual(git_history.rewritten_revision(evidence["prior_revision"]), BASE_REVISION)
        self.assertEqual(evidence["reviewed_at"], "2026-12-03")
        surfaces = {row["path"]: row for row in evidence["reader_surfaces"]}
        self.assertEqual(
            set(surfaces),
            {
                "skills/life-decision-guide/README.md",
                "assets/tw-runtime.js",
                "locales/zh-TW/book/ch01/README.md",
                "locales/zh-TW/book/ch02/README.md",
                "locales/zh-TW/book/ch07/README.md",
                "locales/zh-TW/book/ch13/README.md",
                "locales/zh-TW/book/ch16/README.md",
                "locales/zh-TW/book/ch24/README.md",
                "locales/zh-TW/book/ch19/README.md",
                "locales/zh-TW/book/ch25/README.md",
                "locales/zh-TW/book/ch26/README.md",
                "locales/zh-TW/book/ch34/README.md",
            },
        )
        for path, row in surfaces.items():
            before = subprocess.check_output(
                ["git", "show", git_history.rewritten_git_object_spec(f"{BASE_REVISION}:{path}")], cwd=ROOT
            )
            after = subprocess.check_output(
                ["git", "show", git_history.rewritten_git_object_spec(f"{FOLLOWUP_REVISION}:{path}")], cwd=ROOT
            )
            self.assertEqual(hashlib.sha256(before).hexdigest(), row["before_sha256"])
            self.assertEqual(hashlib.sha256(after).hexdigest(), row["after_sha256"])
            before_text = before.decode("utf-8")
            after_text = after.decode("utf-8")
            expected_after = before_text
            for edit in row["edits"]:
                self.assertEqual(edit["occurrences"], before_text.count(edit["from"]))
                expected_after = expected_after.replace(
                    edit["from"], edit["to"], edit["occurrences"]
                )
                self.assertEqual(after_text.count(edit["to"]), edit["occurrences"])
            self.assertEqual(after_text, expected_after)

    def test_reader_exit_labels_and_status_copy_are_clear(self):
        skill_readme = (ROOT / "skills/life-decision-guide/README.md").read_text(encoding="utf-8")
        self.assertIn("[臺灣版文章目錄](../../locales/zh-TW/README.md)", skill_readme)
        self.assertNotIn("[臺灣版閱讀說明](../../locales/zh-TW/README.md)", skill_readme)
        runtime_script = (ROOT / "assets/tw-runtime.js").read_text(encoding="utf-8")
        self.assertIn("已直接顯示你開啟的站內文章", runtime_script)
        self.assertIn("這不代表該文章符合目前篩選條件或個人資格。", runtime_script)
        self.assertNotIn("已為開啟站內連結而顯示", runtime_script)


if __name__ == "__main__":
    unittest.main()
