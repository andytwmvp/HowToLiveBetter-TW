"""回溯稽核：既有正式正文、導航和原作 765 條均須動態覆蓋。"""
import json
import hashlib
import re
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_report_test_support import current_audit_report
import retroactive_audit as audit


class RetroactiveAuditTests(unittest.TestCase):
    def test_same_day_rechecks_follow_append_only_register_order_not_hash_order(self):
        intermediate = {
            "id": "TW-13-016",
            "reviewed_at": "2026-11-04",
            "after_sha256": "7" * 64,
        }
        final = {
            "id": "TW-13-016",
            "reviewed_at": "2026-11-04",
            "after_sha256": "6" * 64,
        }

        self.assertEqual(
            audit._newest_recheck_records([intermediate, final]),
            [final, intermediate],
        )

    def test_git_json_does_not_retain_duplicate_raw_snapshots(self):
        with tempfile.TemporaryDirectory(prefix="tw-git-json-test-") as folder:
            root = Path(folder)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True)
            (root / "snapshot.json").write_text('{"items": ["台灣"]}', encoding="utf-8")
            (root / "invalid.json").write_text('{', encoding="utf-8")
            subprocess.run(["git", "add", "snapshot.json", "invalid.json"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "snapshot"], cwd=root, check=True)
            revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
            try:
                value = audit._git_json(root, revision, "snapshot.json")
                self.assertEqual(value, {"items": ["台灣"]})
                self.assertIs(audit._git_json(root, revision, "snapshot.json"), value)
                key = (str(root.resolve()), audit.rewritten_revision(revision), "snapshot.json")
                self.assertNotIn(key, audit._GIT_OBJECT_CACHE)
                self.assertEqual(audit._git_blob(root, revision, "snapshot.json"), '{"items": ["台灣"]}'.encode())
                with self.assertRaises(json.JSONDecodeError):
                    audit._git_json(root, revision, "invalid.json")
                invalid_key = (str(root.resolve()), audit.rewritten_revision(revision), "invalid.json")
                self.assertNotIn(invalid_key, audit._GIT_OBJECT_CACHE)
            finally:
                audit._close_git_batch_reader(root)
                for cache in (audit._GIT_OBJECT_CACHE, audit._GIT_JSON_CACHE):
                    for key in list(cache):
                        if key[0] == str(root.resolve()):
                            del cache[key]

    def test_git_blob_reuses_one_batch_process_for_multiple_history_reads(self):
        with tempfile.TemporaryDirectory(prefix="tw-git-batch-test-") as folder:
            root = Path(folder)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True)
            (root / "one.txt").write_text("第一份歷史內容", encoding="utf-8")
            (root / "two.txt").write_text("第二份歷史內容", encoding="utf-8")
            subprocess.run(["git", "add", "one.txt", "two.txt"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "test snapshot"], cwd=root, check=True)
            revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()

            try:
                with patch.object(audit.subprocess, "Popen", wraps=subprocess.Popen) as popen:
                    self.assertEqual(audit._git_blob(root, revision, "one.txt"), "第一份歷史內容".encode())
                    self.assertEqual(audit._git_blob(root, revision, "two.txt"), "第二份歷史內容".encode())
                    self.assertEqual(audit._git_blob(root, revision, "one.txt"), "第一份歷史內容".encode())
                    self.assertEqual(popen.call_count, 1)
            finally:
                close_reader = getattr(audit, "_close_git_batch_reader", None)
                if close_reader:
                    close_reader(root)

    def test_historical_markdown_lookup_still_rejects_paths_outside_taiwan_content(self):
        with tempfile.TemporaryDirectory(prefix="tw-historical-path-test-") as folder:
            root = Path(folder)
            outside = root / "outside"
            outside.mkdir()
            allowed = root / "locales/zh-TW"
            allowed.mkdir(parents=True)
            (allowed / "linked").symlink_to(outside, target_is_directory=True)
            path = "locales/zh-TW/linked/article.md"
            with patch.object(audit, "_git_blob") as git_blob:
                with self.assertRaisesRegex(ValueError, "超出允許目錄"):
                    audit.checked_markdown(root, path, revision="1" * 40)
            git_blob.assert_not_called()

    def test_history_register_index_includes_pull_request_commits_in_merge_commit(self):
        with tempfile.TemporaryDirectory(prefix="tw-merge-history-test-") as folder:
            root = Path(folder)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True)
            subprocess.run(["git", "branch", "-M", "main"], cwd=root, check=True)
            register_path = root / "localization/retroactive-review-register-20261019.json"
            register_path.parent.mkdir(parents=True)
            register_path.write_text(
                json.dumps({"substantive_rechecks": [], "reader_copy_cleanups": []}),
                encoding="utf-8",
            )
            subprocess.run(["git", "add", str(register_path.relative_to(root))], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "initial history"], cwd=root, check=True)
            subprocess.run(["git", "checkout", "-qb", "pull-request"], cwd=root, check=True)

            first = {"id": "TW-13-016", "reviewed_at": "2026-11-03", "after_sha256": "a" * 64}
            data = {"substantive_rechecks": [first], "reader_copy_cleanups": []}
            register_path.write_text(json.dumps(data), encoding="utf-8")
            subprocess.run(["git", "add", str(register_path.relative_to(root))], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "first review in pull request"], cwd=root, check=True)
            first_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()

            second = {"id": "TW-13-016", "reviewed_at": "2026-11-04", "after_sha256": "b" * 64}
            data["substantive_rechecks"].append(second)
            register_path.write_text(json.dumps(data), encoding="utf-8")
            subprocess.run(["git", "add", str(register_path.relative_to(root))], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "follow-up review in pull request"], cwd=root, check=True)
            second_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()

            subprocess.run(["git", "checkout", "main"], cwd=root, check=True, capture_output=True)
            (root / "main-only.txt").write_text("base branch update", encoding="utf-8")
            subprocess.run(["git", "add", "main-only.txt"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "main branch update"], cwd=root, check=True)
            subprocess.run(["git", "merge", "--no-ff", "-qm", "synthetic GitHub pull request merge", "pull-request"], cwd=root, check=True)
            head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()

            try:
                index = audit._history_register_revision_index(root, head)
                first_signature = audit._register_record_signature("substantive_rechecks", first)
                second_signature = audit._register_record_signature("substantive_rechecks", second)
                self.assertEqual(index[first_signature], first_commit)
                self.assertEqual(index[second_signature], second_commit)
                revisions = audit._HISTORY_REVISIONS_CACHE[(str(root.resolve()), head)]
                self.assertLess(revisions.index(first_commit), revisions.index(second_commit))
            finally:
                audit._HISTORY_REGISTER_INDEX_CACHE.pop((str(root.resolve()), head), None)
                audit._HISTORY_REVISIONS_CACHE.pop((str(root.resolve()), head), None)

    def test_substantive_recheck_uses_its_committed_snapshot_after_metadata_cleanup(self):
        with tempfile.TemporaryDirectory(prefix="tw-recheck-snapshot-test-") as folder:
            root = Path(folder)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True)
            subprocess.run(["git", "branch", "-M", "main"], cwd=root, check=True)
            register_path = root / "localization/retroactive-review-register-20261019.json"
            runtime_path = root / "localization/tw-edition/runtime.json"
            register_path.parent.mkdir(parents=True)
            runtime_path.parent.mkdir(parents=True)
            item_before = {"id": "TW-26-005", "title": "舊標題", "body": "舊正文", "question": "原問題"}
            register = {"substantive_rechecks": [], "reader_copy_cleanups": []}
            register_path.write_text(json.dumps(register), encoding="utf-8")
            runtime_path.write_text(json.dumps({"items": [item_before]}), encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "initial reader snapshot"], cwd=root, check=True)
            prior_revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()

            reviewed_item = {"id": "TW-26-005", "title": "舊標題", "body": "核對後正文", "question": "原問題"}
            record = {
                "id": reviewed_item["id"],
                "reviewed_at": "2026-11-07",
                "prior_revision": prior_revision,
                "before_sha256": hashlib.sha256(item_before["body"].encode()).hexdigest(),
                "after_sha256": hashlib.sha256(reviewed_item["body"].encode()).hexdigest(),
            }
            register["substantive_rechecks"].append(record)
            runtime_path.write_text(json.dumps({"items": [reviewed_item]}), encoding="utf-8")
            register_path.write_text(json.dumps(register), encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "append substantive recheck"], cwd=root, check=True)
            reviewed_revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()

            cleaned_item = {**reviewed_item, "title": "臺灣常用標題"}
            register["reader_copy_cleanups"].append({
                "id": reviewed_item["id"],
                "transform": "reader_copy_cleanup_v6",
                "before_sha256": record["after_sha256"],
                "after_sha256": record["after_sha256"],
            })
            runtime_path.write_text(json.dumps({"items": [cleaned_item]}), encoding="utf-8")
            register_path.write_text(json.dumps(register), encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "append metadata-only reader cleanup"], cwd=root, check=True)

            current = json.loads(runtime_path.read_text(encoding="utf-8"))["items"][0]
            recovered = audit._substantive_recheck_item(root, record, current)
            self.assertEqual(recovered, reviewed_item)
            head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
            signature = audit._register_record_signature("substantive_rechecks", record)
            self.assertEqual(audit._history_register_revision_index(root, head)[signature], reviewed_revision)

    def test_explicit_recheck_supersession_requires_exact_prior_record(self):
        previous = {
            "id": "TW-17-005",
            "reviewed_at": "2026-11-02",
            "prior_revision": "a" * 40,
            "before_sha256": "b" * 64,
            "after_sha256": "c" * 64,
            "prior_review_sha256": "d" * 64,
        }
        later = {
            **previous,
            "reviewed_at": "2026-11-03",
            "after_sha256": "e" * 64,
        }
        pointer_fields = (
            "id", "reviewed_at", "prior_revision", "before_sha256",
            "after_sha256", "prior_review_sha256",
        )
        later["supersedes"] = {field: previous[field] for field in pointer_fields}
        self.assertTrue(audit._recheck_record_supersedes(later, previous))

        for field in pointer_fields:
            with self.subTest(field=field):
                malformed = {**later, "supersedes": dict(later["supersedes"])}
                malformed["supersedes"][field] = "wrong"
                self.assertFalse(audit._recheck_record_supersedes(malformed, previous))

        same_day = {**later, "reviewed_at": previous["reviewed_at"]}
        self.assertFalse(audit._recheck_record_supersedes(same_day, previous))

    def test_reader_copy_cleanup_removes_process_footer_but_keeps_source_and_limits(self):
        normalize = getattr(audit, "normalize_reader_copy", None)
        self.assertTrue(callable(normalize), "稽核器需提供可重現的讀者正文整理規則")
        body = (
            "# 指引標題\n\n"
            "目前沒有能代表全臺個人風險的統計資料。緊急情況請先撥119。\n\n"
            "## 官方來源及改寫說明\n\n"
            "- [主管機關：現行規定](https://example.gov.tw/rule)\n\n"
            "原作固定ID：TW-01-001。AI輔助來源核對：2026-10-28；"
            "預定複查：2027-01-31。未取得獨立專業審閱。\n"
        )
        cleaned, removed = normalize(body)
        self.assertEqual(
            cleaned,
            "# 指引標題\n\n"
            "目前沒有能代表全臺個人風險的統計資料。緊急情況請先撥119。\n\n"
            "## 參考資料\n\n"
            "- [主管機關：現行規定](https://example.gov.tw/rule)\n",
        )
        self.assertEqual(len(removed), 1)
        self.assertIn("AI輔助來源核對", removed[0])

    def test_reader_copy_cleanup_keeps_useful_current_law_limits_from_process_footer(self):
        body = (
            "# 指引標題\n\n本文整理一般辦理步驟。\n\n"
            "資料查閱日期：2026-10-28。AI輔助來源核對，尚未取得獨立法律專業審閱。"
            "法規資料庫整編截至2026-10-16；之後的修正、個案資格及申辦期限，請向主管機關確認。\n"
        )
        cleaned, removed = audit.normalize_reader_copy(body)
        self.assertEqual(
            cleaned,
            "# 指引標題\n\n本文整理一般辦理步驟。\n\n"
            "法規可能更新，個案資格及申辦期限請向主管機關確認。\n",
        )
        self.assertEqual(len(removed), 1)
        self.assertIn("AI輔助來源核對", removed[0])

    def test_reader_copy_cleanup_removes_review_status_inside_article_without_losing_facts(self):
        body = (
            "# 指引標題\n\n"
            "目前沒有同口徑的個人暴露分母可用來估算發生率。"
            "雇主補償、保險給付及民事賠償是不同請求，是否適用由個案依法判斷，"
            "本輪AI來源核對不是醫療或法律專業簽證。\n\n"
            "## 參考資料\n\n請依所在地主管機關資訊確認實際辦理方式。\n"
        )
        cleaned, _ = audit.normalize_reader_copy(body)
        self.assertEqual(
            cleaned,
            "# 指引標題\n\n"
            "目前沒有同口徑的個人暴露分母可用來估算發生率。"
            "雇主補償、保險給付及民事賠償是不同請求，是否適用由個案依法判斷。\n\n"
            "## 參考資料\n\n請依所在地主管機關資訊確認實際辦理方式。\n",
        )

    def test_reader_copy_cleanup_keeps_a_source_link_embedded_in_an_editor_note(self):
        url = "https://example.gov.tw/statistics"
        body = (
            "# 指引標題\n\n"
            f"本輪以[主管機關統計表]({url})核對資料。\n\n"
            "緊急情況請先撥119。\n"
        )
        cleaned, _ = audit.normalize_reader_copy(body)
        self.assertNotIn("本輪", cleaned)
        self.assertIn(f"[主管機關統計表]({url})", cleaned)
        self.assertIn("119", cleaned)

    def test_reader_copy_cleanup_removes_cross_jurisdiction_editorial_comparison(self):
        body = (
            "若可能暴露尚在72小時內，先儘速就醫評估PEP。"
            "臺灣不是照搬中國疾控中心服務。"
            "一般想確認感染狀況者，可預約疾管署列出的匿名篩檢點。\n"
        )
        cleaned, _ = audit.normalize_reader_copy(body)
        self.assertNotIn("中國", cleaned)
        self.assertIn("先儘速就醫評估PEP", cleaned)
        self.assertIn("疾管署列出的匿名篩檢點", cleaned)

    def test_reader_item_cleanup_covers_every_exported_field_and_keeps_taiwan_guidance(self):
        normalize = getattr(audit, "normalize_reader_item", None)
        self.assertTrue(callable(normalize), "稽核器需整理網站與離線匯出會顯示的所有文章欄位")
        item = {
            "id": "TW-17-007",
            "title": "長期失能先撥1966申請照管評估，別找中國長護險",
            "body": (
                "# 長期失能先撥1966申請照管評估，別找中國長護險\n\n"
                "照顧需求先撥1966，急症先撥119。\n\n"
                "目前沒有同定義的全臺失能發生率資料，不推估個人風險。\n\n"
                "臺灣不是中國醫保制度；AI輔助再審尚待專業簽證。\n"
            ),
            "limits": "聘有外籍家庭看護者仍可能符合部分長照服務；AI輔助審閱尚未取得專業簽證。",
            "question": "我已理解「長期失能先撥1966申請照管評估，別找中國長護險」的做法嗎？",
            "source_ids": ["ch17_ltc"],
            "target_path": "locales/zh-TW/book/ch17/TW-17-007.md",
        }
        cleaned, removed = normalize(item)
        self.assertEqual(cleaned["title"], "長期失能照護服務：先撥1966申請評估")
        self.assertTrue(cleaned["body"].startswith("# 長期失能照護服務：先撥1966申請評估\n"))
        self.assertIn("急症先撥119", cleaned["body"])
        self.assertIn("目前沒有同定義的全臺失能發生率資料", cleaned["body"])
        self.assertNotIn("中國", cleaned["body"] + cleaned["title"] + cleaned["limits"] + cleaned["question"])
        self.assertNotIn("AI輔助", cleaned["body"] + cleaned["limits"])
        self.assertIn("部分長照服務", cleaned["limits"])
        self.assertIn("申請評估", cleaned["question"])
        self.assertEqual(cleaned["source_ids"], item["source_ids"])
        self.assertTrue(removed)

    def test_reader_item_cleanup_record_hashes_every_reader_field(self):
        normalize = getattr(audit, "normalize_reader_item", None)
        validate = getattr(audit, "documented_reader_item_cleanup", None)
        self.assertTrue(callable(normalize))
        old = {
            "id": "TW-17-007",
            "title": "長期失能先撥1966申請照管評估，別找中國長護險",
            "body": "# 長期失能先撥1966申請照管評估，別找中國長護險\n\n可撥1966申請評估。\n",
            "limits": "AI輔助審閱，仍待專家簽證。",
            "question": "我已理解「長期失能先撥1966申請照管評估，別找中國長護險」的臺灣適用對象、費用、來源與例外嗎？",
            "source_ids": ["ch17_ltc"],
        }
        new, _ = normalize(old)
        record = audit.make_reader_copy_cleanup_record(old, new, "36951e5b0a3d88550e4b28f6e3c67f99b510d8ac")
        self.assertTrue(validate(old, new, record))
        altered = dict(new, limits="changed")
        self.assertFalse(validate(old, altered, record))

    def test_history_check_does_not_walk_body_hash_for_limits_only_cleanup(self):
        previous = {"id": "TW-02-029", "body": "原始版本"}
        reviewed = {"id": "TW-02-029", "body": "完成實質再審的正文"}
        reviewed_sha = hashlib.sha256(reviewed["body"].encode("utf-8")).hexdigest()
        old_sha = hashlib.sha256(previous["body"].encode("utf-8")).hexdigest()
        cleanup = {"before_sha256": reviewed_sha, "after_sha256": reviewed_sha}
        record = {"id": "TW-02-029", "after_sha256": reviewed_sha}
        case = unittest.TestCase()

        def cleanup_prior(
            _root, _item, _cleanup, target_sha256=None,
            target_reader_sha256=None,
        ):
            self.assertEqual(target_sha256, reviewed_sha)
            self.assertIsNone(target_reader_sha256)
            return reviewed

        with patch.object(audit, "_reader_copy_cleanup_for", return_value=cleanup), \
             patch.object(audit, "_pre_cleanup_reviewed_item", side_effect=cleanup_prior) as prior, \
             patch.object(audit, "load", return_value={"substantive_rechecks": [record]}), \
             patch.object(audit, "documented_revision", return_value=True), \
             patch.object(audit, "validate_recheck_history"):
            audit.assert_preserved_or_rechecked(case, previous, reviewed)

        self.assertTrue(prior.call_args_list)
        self.assertEqual({call.args[3] for call in prior.call_args_list}, {reviewed_sha})
        self.assertEqual({
            call.args[4] if len(call.args) > 4
            else call.kwargs.get("target_reader_sha256")
            for call in prior.call_args_list
        }, {None})
        self.assertNotEqual(old_sha, reviewed_sha)

    def test_body_neutral_cleanup_does_not_invent_an_older_body_edge(self):
        current = {
            "id": "TW-02-029",
            "title": "在地指引",
            "body": "完成實質再審的正文",
            "limits": "已整理的讀者限制。",
            "question": "讀者自我檢視問題？",
        }
        previous = dict(current, limits="原審閱限制；內部流程文字。")
        current_body_sha = hashlib.sha256(current["body"].encode("utf-8")).hexdigest()
        older_body_sha = hashlib.sha256("更早的正文".encode("utf-8")).hexdigest()
        cleanup = {
            "id": current["id"],
            "transform": "reader_copy_cleanup_v4",
            "before_sha256": current_body_sha,
            "after_sha256": current_body_sha,
            "before_reader_sha256": audit._reader_fields_sha256(previous),
            "after_reader_sha256": audit._reader_fields_sha256(current),
        }
        review_marker = {
            key: cleanup[key]
            for key in (
                "transform", "before_sha256", "after_sha256",
                "before_reader_sha256", "after_reader_sha256",
            )
        }

        with patch.object(
            audit, "load", return_value={
                "reader_copy_cleanup": review_marker,
                "target_sha256": cleanup["after_sha256"],
                "source_reviewed_sha256": cleanup["before_sha256"],
            }
        ), patch.object(
            audit, "validate_reader_copy_cleanup_history", return_value=previous
        ), patch.object(
            audit, "_historical_reader_copy_edges",
            return_value=[],
        ):
            result = audit._pre_cleanup_reviewed_item(
                audit.ROOT, current, cleanup, older_body_sha
            )

        self.assertEqual(result, previous)

    def test_body_neutral_cleanup_can_follow_an_earlier_content_cleanup(self):
        current = {
            "id": "TW-19-001",
            "title": "讀者可見標題",
            "body": "完成文字整理後的正文",
            "limits": "讀者可見限制。",
            "question": "自我檢視問題？",
        }
        previous = dict(current, title="整理前標題")
        reviewed = dict(current, title="實質審閱時的標題", body="實質審閱時的正文")
        current_body_sha = hashlib.sha256(current["body"].encode("utf-8")).hexdigest()
        reviewed_body_sha = hashlib.sha256(reviewed["body"].encode("utf-8")).hexdigest()
        cleanup = {
            "id": current["id"],
            "transform": "reader_copy_cleanup_v6",
            "before_sha256": current_body_sha,
            "after_sha256": current_body_sha,
            "before_reader_sha256": audit._reader_fields_sha256(previous),
            "after_reader_sha256": audit._reader_fields_sha256(current),
        }
        review_marker = {
            key: cleanup[key]
            for key in (
                "transform", "before_sha256", "after_sha256",
                "before_reader_sha256", "after_reader_sha256",
            )
        }
        content_edge = {
            "before_sha256": reviewed_body_sha,
            "after_sha256": current_body_sha,
        }
        body_neutral_edge = cleanup
        edges = [
            (reviewed, previous, content_edge),
            (previous, current, body_neutral_edge),
        ]

        with patch.object(
            audit, "load", return_value={
                "reader_copy_cleanup": review_marker,
                "target_sha256": cleanup["after_sha256"],
                "source_reviewed_sha256": cleanup["before_sha256"],
            }
        ), patch.object(
            audit, "validate_reader_copy_cleanup_history", return_value=previous
        ), patch.object(
            audit, "_historical_reader_copy_edges", return_value=edges
        ):
            result = audit._pre_cleanup_reviewed_item(
                audit.ROOT, current, cleanup, reviewed_body_sha
            )

        self.assertEqual(result, reviewed)

    def test_reader_copy_cleanup_record_allows_only_the_declared_transform(self):
        validate = getattr(audit, "documented_reader_cleanup", None)
        self.assertTrue(callable(validate), "稽核器需驗證非實質性正文整理紀錄")
        before_body = (
            "# 指引標題\n\n可執行的安全步驟。\n\n"
            "## 官方來源及改寫說明\n\n"
            "- [主管機關](https://example.gov.tw/rule)\n\n"
            "原作固定ID：TW-01-001。AI輔助來源核對：2026-10-28。\n"
        )
        after_body, _ = audit.normalize_reader_copy(before_body)
        old = {"id": "TW-01-001", "title": "指引標題", "body": before_body,
               "reviewed_at": "2026-10-28", "source_ids": ["source"]}
        new = dict(old, body=after_body)
        import hashlib
        record = {
            "id": old["id"],
            "before_sha256": hashlib.sha256(before_body.encode()).hexdigest(),
            "after_sha256": hashlib.sha256(after_body.encode()).hexdigest(),
            "transform": "reader_copy_cleanup_v1",
        }
        self.assertTrue(validate(old, new, record))
        altered = dict(new, body=after_body.replace("可執行的安全步驟", "錯誤的安全步驟"))
        self.assertFalse(validate(old, altered, record))
        altered_title = dict(new, title="其他標題")
        self.assertFalse(validate(old, altered_title, record))

    def test_reader_guides_replace_internal_item_ids_with_descriptive_links(self):
        root = audit.ROOT
        emergency = (root / "locales/zh-TW/guides/全民安全與防災準備.md").read_text(encoding="utf-8")
        workplace = (root / "locales/zh-TW/guides/職業安全與健康.md").read_text(encoding="utf-8")
        emergency_clean, _ = audit.normalize_reader_copy(emergency)
        workplace_clean, _ = audit.normalize_reader_copy(workplace)
        self.assertNotIn("對照本專案的 TW-13-030", emergency_clean)
        self.assertIn("[地震時先保護頭頸", emergency_clean)
        self.assertNotIn("依TW-01-046", workplace_clean)
        self.assertIn("[局限空間安全指引]", workplace_clean)
        self.assertNotIn("本文查閱日為", emergency_clean)
        self.assertNotIn("本輪專業審查", workplace_clean)

    def test_reader_medical_limit_saying_text_does_not_replace_assessment_is_preserved(self):
        disclaimer = "本文不取代醫療評估。"
        item = {
            "id": "TW-02-011",
            "title": "步數與活動量",
            "body": "依體能逐步增加活動。",
            "limits": "個人疾病、孕期、年齡與用藥會影響活動安全；" + disclaimer,
            "question": "我是否已了解適用限制？",
        }
        cleaned, removed = audit.normalize_reader_item_v5(item)
        self.assertEqual(cleaned, item)
        self.assertEqual(removed, [])

    def test_chapter_menus_use_reader_facing_article_titles_without_internal_ids(self):
        root = audit.ROOT / "locales/zh-TW/book"
        for path in sorted(root.glob("ch*/README.md")):
            with self.subTest(path=path.name):
                source = path.read_text(encoding="utf-8")
                self.assertNotRegex(source, r"\[(?:TW-\d{2}-\d{3}|TW-NAV-\d{3})\s")

    def test_reader_runtime_has_no_internal_review_workflow_copy(self):
        runtime = json.loads((audit.ROOT / "localization/tw-edition/runtime.json").read_text(encoding="utf-8"))
        workflow = re.compile(
            r"原作固定\s*ID|原作條目ID|本文條目ID|臺?灣獨立改寫|"
            r"本(?:次|輪|批)(?:AI輔助|實質再審|直接讀取|逐頁核對|讀取|實讀|查核|查閱|檢索|未通讀|未讀|未取得|再核對|沒有核實)|"
            r"本輪|本批|臺?灣事件頻率再審|本次補入|本次補充實讀|本次以研究摘要|"
            r"本(?:次|輪)(?:只讀|目視|讀取並目視|沒有實測|只見入口)|"
            r"本文以臺灣政府及公立醫院公開HTML資料獨立編修|依臺灣警政求援流程重寫|"
            r"改(?:為|成)臺灣|(?:加入|補入|新增)臺灣|改採院前症狀|此為公開臺灣.*編輯核對|"
            r"本篇不是.{0,35}(?:專業|正式認證|驗收)|本文不採用.{0,60}(?:比率|比例|風險)|"
            r"查閱日期：20\d{2}|實質再審（20\d{2}|資料查閱日期：|"
            r"AI(?:輔助)?(?:來源)?(?:核對|再審)|資料庫整編(?:截止|至)|"
            r"預定複查日|下次複查|非獨立(?:法律|醫療|專業)審閱"
        )
        for item in runtime["items"]:
            digest = hashlib.sha256(item["body"].encode("utf-8")).hexdigest()
            active_cleanup = audit._reader_copy_cleanup_for(
                audit.ROOT, item["id"], digest, audit._reader_fields_sha256(item)
            )
            if active_cleanup:
                previous = audit.validate_reader_copy_cleanup_history(
                    audit.ROOT, active_cleanup, item
                )
                cleaned = item
                self.assertTrue(
                    audit.documented_reader_item_cleanup(previous, item, active_cleanup),
                    f"{item['id']} 尚未依記錄整理成實際閱讀文字",
                )
            else:
                cleaned, _ = audit.normalize_reader_item_v5(item)
                self.assertEqual(cleaned, item, f"{item['id']} 尚未整理成實際閱讀文字")
            if item.get("target_path"):
                target = audit.ROOT / item["target_path"]
                self.assertEqual(target.read_text(encoding="utf-8"), item["body"])
            for field in ("title", "body", "limits", "question"):
                with self.subTest(item=item["id"], field=field):
                    self.assertFalse(workflow.search(cleaned.get(field, "")))

        fall_item = next(item for item in runtime["items"] if item["id"] == "TW-01-013")
        self.assertIn("未列該估計的原始事件人數", fall_item["limits"])
        self.assertNotIn("AI來源核對", fall_item["limits"])

    def test_reader_runtime_uses_taiwan_terms_and_descriptive_cross_references(self):
        runtime = json.loads((audit.ROOT / "localization/tw-edition/runtime.json").read_text(encoding="utf-8"))
        internal_id = re.compile(r"\bTW-(?:\d{2}-\d{3}|NAV-\d{3})\b")
        for item in runtime["items"]:
            for field in ("title", "body", "limits", "question"):
                value = item.get(field, "")
                with self.subTest(item=item["id"], field=field):
                    self.assertNotIn("用戶", value)
                    if field == "limits":
                        self.assertTrue(value.strip(), "每篇都要留下讀者看得懂的適用限制")
                    visible = re.sub(r"<!--.*?-->", "", value, flags=re.DOTALL)
                    visible = re.sub(r"\[[^\]]+\]\([^)]+\)", "", visible)
                    self.assertFalse(internal_id.search(visible))

        items = {item["id"]: item for item in runtime["items"]}
        item_text = "\n".join(item["body"] for item in runtime["items"])
        self.assertIn("[大量出血的處理方式](TW-13-012.md)", item_text)
        self.assertIn("[疑似HIV暴露後儘早評估PEP](TW-13-038.md)", item_text)
        self.assertIn("公開摘要未列完整方法與補充資料", items["TW-23-002"]["limits"])
        self.assertIn("法律責任依個案事證判斷", items["TW-15-001"]["limits"])
        self.assertIn("法律扶助申請須經資格與個案審查", items["TW-15-002"]["limits"])
        self.assertIn("付款前仍要核對契約", items["TW-15-003"]["limits"])
        self.assertIn("請向1966", items["TW-17-007"]["limits"])

    def test_reader_copy_cleanup_rewrites_batch_notes_as_useful_taiwan_guidance(self):
        runtime = json.loads((audit.ROOT / "localization/tw-edition/runtime.json").read_text(encoding="utf-8"))
        items = {item["id"]: item for item in runtime["items"]}
        self.assertIn("這項研究不代表所有科目和課程", items["TW-23-017"]["body"])
        self.assertIn("臺灣考試或資訊科技職務", items["TW-23-019"]["body"])
        self.assertIn("全道路死亡數不能用來估算安全座椅的保護效果", items["TW-01-010"]["body"])
        self.assertIn(
            "這是依死因分類的死亡統計，不是跌倒事件數或跌倒者的致死率，也不能解讀為個人每年跌倒的機率。",
            items["TW-01-013"]["body"],
        )
        self.assertIn(
            "不能與上方調查比例相除或合併，也不能將不同年齡層的粗死亡率直接取平均",
            items["TW-01-013"]["body"],
        )
        self.assertIn("不能視為臺灣目前盛行率", items["TW-01-029"]["body"])
        # Preserve the statistical meaning through later substantive rechecks.
        af_body = items["TW-01-044"]["body"]
        for evidence in ("2021年", "32,817例", "169.06", "112.38", "10萬人年", "不能當成心悸者個人機率"):
            self.assertIn(evidence, af_body)
        self.assertNotIn("罰則依物品、來源地、行為及現行法令判斷，罰則", items["TW-21-013"]["body"])
        self.assertNotIn("本篇另核對", items["TW-NAV-011"]["body"])
        self.assertNotIn("人民幣改標新臺幣", items["TW-07-009"]["body"])
        self.assertNotIn("改按臺灣戶政司", items["TW-07-011"]["body"])
        self.assertIn("返家後用藥、活動注意事項", items["TW-13-002"]["body"])
        self.assertNotIn("本次頭部外傷分流來源", items["TW-13-002"]["body"])
        self.assertNotIn("保留前次查閱日", items["TW-13-023"]["body"])
        self.assertNotIn("AI未實際登入", items["TW-24-005"]["body"])
        self.assertIn("整理資料有助醫療人員瞭解病況", items["TW-24-005"]["body"])
        for key in ("TW-24-010", "TW-24-015", "TW-17-005"):
            self.assertNotIn("AI不是", items[key]["body"], key)
        self.assertIn("止血帶只用於危及生命的四肢大量出血", items["TW-13-012"]["body"])
        self.assertNotIn("將止血帶限縮", items["TW-13-012"]["body"])
        self.assertNotIn("補上失溫", items["TW-13-014"]["body"])
        self.assertNotIn("明確區分可逃生路線", items["TW-13-024"]["body"])
        for key in ("TW-13-021", "TW-13-022", "TW-13-027"):
            self.assertNotIn("不是個案診療或作業合格認證", items[key]["body"], key)
        self.assertIn("工作場所的機具防護、風險評估與教育訓練", items["TW-01-042"]["body"])
        for key in ("TW-07-008", "TW-07-012", "TW-17-010", "TW-24-008", "TW-24-011",
                    "TW-25-003", "TW-25-009", "TW-25-010", "TW-25-011"):
            body = items[key]["body"]
            self.assertNotIn("臺灣改寫與來源重核", body, key)
            self.assertNotIn("本次核對第", body, key)
            self.assertNotIn("獨立改寫", body, key)
        self.assertIn("目前沒有臺灣長者遛狗時跌倒的全國統計", items["TW-17-010"]["body"])
        self.assertIn("《醫療法》", items["TW-24-008"]["body"])
        self.assertIn("一般致謝不等於違法", items["TW-24-011"]["body"])
        self.assertIn("預估天數僅供參考", items["TW-25-003"]["body"])
        self.assertIn("不能用來估算個人請領機率", items["TW-25-009"]["body"])

    def test_recent_reader_copy_normalization_is_reproducible_and_complete(self):
        runtime = json.loads((audit.ROOT / "localization/tw-edition/runtime.json").read_text(encoding="utf-8"))
        items = {item["id"]: item for item in runtime["items"]}
        register = audit.load(audit.ROOT, "localization/retroactive-review-register-20261019.json")
        cleanup_rows = register["reader_copy_cleanups"]

        for key in ("TW-13-012", "TW-13-023", "TW-13-027", "TW-07-008", "TW-07-012",
                    "TW-17-010", "TW-24-008", "TW-24-011", "TW-25-003", "TW-25-009",
                    "TW-25-010", "TW-25-011"):
            if key in {"TW-13-012", "TW-13-027"}:
                row = next(row for row in reversed(cleanup_rows) if row["id"] == key)
            else:
                digest = hashlib.sha256(items[key]["body"].encode("utf-8")).hexdigest()
                current_rechecks = [row for row in register["substantive_rechecks"]
                                    if row["id"] == key and row["after_sha256"] == digest]
                if current_rechecks:
                    self.assertEqual(len(current_rechecks), 1, key)
                    audit.validate_recheck_history(audit.ROOT, current_rechecks[0], items[key])
                    normalized, _ = audit.normalize_reader_item(items[key])
                    self.assertEqual(normalized, items[key], key)
                    continue
                row = next(row for row in cleanup_rows
                           if row["id"] == key and row["after_sha256"] == digest)
            previous_runtime = audit._git_json(
                audit.ROOT, row["prior_revision"], "localization/tw-edition/runtime.json"
            )
            previous = next(item for item in previous_runtime["items"] if item["id"] == key)
            if row["transform"] in {"reader_copy_cleanup_v5", "reader_copy_cleanup_v6"}:
                normalize_copy = (audit.apply_reader_copy_edits
                                  if row["transform"] == "reader_copy_cleanup_v5"
                                  else audit.apply_reader_copy_field_edits)
                normalized = normalize_copy(previous, row)
                normalized_sha = hashlib.sha256(normalized["body"].encode("utf-8")).hexdigest()
                current_sha = hashlib.sha256(items[key]["body"].encode("utf-8")).hexdigest()
                if normalized == items[key]:
                    audit.validate_reader_copy_cleanup_history(audit.ROOT, row, items[key])
                else:
                    # A later substantive recheck may supersede a previously
                    # validated reader-copy edge. Validate the immutable edge
                    # at its historical snapshot, then follow it to the live
                    # substantive review instead of comparing old text to the
                    # newer runtime body.
                    historical_edges = [
                        edge for edge in audit._historical_reader_copy_edges(audit.ROOT, key)
                        if edge[2] == row
                    ]
                    self.assertEqual(len(historical_edges), 1, key)
                    self.assertEqual(historical_edges[0][0], previous, key)
                    self.assertEqual(historical_edges[0][1], normalized, key)
                    linked_rechecks = [
                        item for item in register["substantive_rechecks"]
                        if item["id"] == key
                        and item["before_sha256"] == normalized_sha
                        and item["after_sha256"] == current_sha
                    ]
                    self.assertEqual(len(linked_rechecks), 1, key)
                    recheck = linked_rechecks[0]
                    self.assertEqual(recheck["previous_body"], normalized["body"], key)
                    prior_runtime = audit._git_json(
                        audit.ROOT, recheck["prior_revision"], "localization/tw-edition/runtime.json"
                    )
                    prior_item = next(item for item in prior_runtime["items"] if item["id"] == key)
                    self.assertEqual(prior_item["body"], normalized["body"], key)
                    audit.validate_recheck_history(audit.ROOT, recheck, items[key])
                continue
            normalize = {
                "reader_copy_cleanup_v2": audit.normalize_reader_item,
                "reader_copy_cleanup_v3": audit.normalize_reader_item_v3,
                "reader_copy_cleanup_v4": audit.normalize_reader_item_v4,
            }[row["transform"]]
            normalized, _ = normalize(previous)
            if key in {"TW-13-012", "TW-13-027"}:
                digest = hashlib.sha256(normalized["body"].encode("utf-8")).hexdigest()
                recheck = next(item for item in register["substantive_rechecks"]
                               if item["id"] == key and item["before_sha256"] == digest)
                self.assertEqual(recheck["previous_body"], normalized["body"])
                if key in {"TW-13-012", "TW-13-027"}:
                    # Later substantive reviews advance the current body and
                    # review file. Keep the earlier cleanup edge immutable,
                    # verify the hash chain joins, and validate the latest edge.
                    current_digest = hashlib.sha256(items[key]["body"].encode("utf-8")).hexdigest()
                    latest = next(item for item in reversed(register["substantive_rechecks"])
                                  if item["id"] == key and item["after_sha256"] == current_digest)
                    prior_runtime = audit._git_json(
                        audit.ROOT, latest["prior_revision"], "localization/tw-edition/runtime.json"
                    )
                    prior_item = next(item for item in prior_runtime["items"] if item["id"] == key)
                    prior_digest = hashlib.sha256(prior_item["body"].encode("utf-8")).hexdigest()
                    self.assertEqual(recheck["after_sha256"], latest["before_sha256"])
                    self.assertEqual(latest["before_sha256"], prior_digest)
                    self.assertEqual(latest["previous_body"], prior_item["body"])
                    audit.validate_recheck_history(audit.ROOT, latest, items[key])
                else:
                    audit.validate_recheck_history(audit.ROOT, recheck, items[key])
            else:
                self.assertEqual(normalized, items[key], key)

        self.assertNotIn("特殊傷勢依119指導，\n", items["TW-13-012"]["body"])
        self.assertIn("有人受傷、受困於危險地點或需要搜救時", items["TW-13-027"]["body"])
        self.assertIn("本指南不能取代醫療診斷或職安人員對工作現場的評估。", items["TW-13-023"]["body"])

    def test_high_risk_reader_copy_keeps_its_professional_review_limit(self):
        runtime = json.loads((audit.ROOT / "localization/tw-edition/runtime.json").read_text(encoding="utf-8"))
        item = next(value for value in runtime["items"] if value["id"] == "TW-13-042")
        notice = "本篇尚未經醫療、社工、法律及急救專業人員獨立審閱；"
        review = json.loads((audit.ROOT / "localization/reviews/TW-13-042.json").read_text(encoding="utf-8"))
        register = audit.load(audit.ROOT, "localization/retroactive-review-register-20261019.json")
        self.assertNotIn(notice, item["body"])
        self.assertIn("若要處理個人安全、醫療或保護需求，可請醫療人員、社工或113協助轉介。", item["body"])
        self.assertIn("AI輔助", review["reviewer"])
        self.assertTrue(any("未取得性侵害服務、醫療、社工或法律專業人員獨立審閱" in limit for limit in review["limits"]))
        self.assertTrue(any("未取得性侵害服務、醫療、社工或法律專業人員獨立審閱" in limit
                            for row in register["substantive_rechecks"] if row["id"] == item["id"]
                            for limit in row["limits"]))
        self.assertNotIn("器官條例", item["body"])
        self.assertNotIn("本次實質再審", item["body"])

    def test_readme_and_reading_guide_present_plain_taiwan_reading_directions(self):
        readme = (audit.ROOT / "README.md").read_text(encoding="utf-8")
        guide = (audit.ROOT / "REPOSITORY_GUIDE.md").read_text(encoding="utf-8")
        edition_index = (audit.ROOT / "locales/zh-TW/README.md").read_text(encoding="utf-8")
        self.assertIn("開始閱讀", readme)
        self.assertIn("依章節找文章", readme)
        self.assertIn("在電腦上閱讀及使用生活自我檢視", readme)
        self.assertNotIn("](selfcheck.html)", readme)
        self.assertNotIn("已核對的臺灣內容", readme)
        self.assertIn("在電腦上開啟閱讀頁面", readme)
        self.assertIn("目錄未列出的主題，目前沒有可供閱讀的台灣版指引", readme)
        self.assertNotIn("請從網站", readme)
        self.assertIn("在電腦上閱讀", guide)
        self.assertIn("開啟終端機，下載專案並切換到資料夾", guide)
        self.assertIn("閱讀頁開啟後，在瀏覽器前往 http://127.0.0.1:8000/", guide)
        self.assertIn("py -3 -m http.server 8000 --bind 127.0.0.1", guide)
        self.assertIn("python3 -m http.server 8000 --bind 127.0.0.1", guide)
        self.assertNotIn("已核對的臺灣內容", guide)
        self.assertIn("目錄未列出的主題，目前沒有可供閱讀的台灣版指引", guide)
        self.assertIn("沒有可供閱讀的台灣版指引", edition_index)
        runtime = json.loads((audit.ROOT / "localization/tw-edition/runtime.json").read_text(encoding="utf-8"))
        self.assertIn("目錄未列出的主題，目前沒有可供閱讀的台灣版指引", runtime["scope"])
        for path in ("index.html", "selfcheck.html"):
            page = (audit.ROOT / path).read_text(encoding="utf-8")
            self.assertIn(runtime["scope"], page)
        self.assertIn("尚無該主題的臺灣指引", (audit.ROOT / "assets/tw-runtime.js").read_text(encoding="utf-8"))
        self.assertIn("要製作原作 PDF", guide)
        self.assertIn("node tools/pdf/build.mjs", guide)
        self.assertIn("要找台灣生活指引", guide)

    def test_reader_entry_pages_do_not_contain_batch_audit_logs(self):
        paths = (
            audit.ROOT / "README.md",
            audit.ROOT / "REPOSITORY_GUIDE.md",
            audit.ROOT / "SUPPORT.md",
            audit.ROOT / "ATTRIBUTION.md",
            audit.ROOT / "locales/zh-TW/README.md",
            audit.ROOT / "locales/zh-TW/book/14-帳號與資訊安全.md",
            audit.ROOT / "locales/zh-TW/book/07-失業與生活困難時的支持.md",
            audit.ROOT / "locales/zh-TW/book/15-租屋與買房.md",
            audit.ROOT / "locales/zh-TW/book/19-在職離職與職業災害.md",
            audit.ROOT / "locales/zh-TW/book/23-學習技能與職涯發展.md",
            audit.ROOT / "locales/zh-TW/guides/全民安全與防災準備.md",
            audit.ROOT / "locales/zh-TW/guides/職業安全與健康.md",
            *sorted((audit.ROOT / "locales/zh-TW/book").glob("ch*/README.md")),
        )
        workflow = re.compile(
            r"本批(?:證據|已|再審)|本輪(?:已|共|AI)|本次實質再審|"
            r"專業審閱仍待(?:取得|完成)|累計\d+筆AI|資料查閱日期：|"
            r"PR #\d+|本輪核對紀錄|來源與修改範圍|性質為額外導航|更新查核紀錄"
        )
        for path in paths:
            with self.subTest(path=path.name):
                self.assertFalse(workflow.search(path.read_text(encoding="utf-8")))
        self.assertIn(
            "[第14章文章目錄](ch14/README.md)",
            (audit.ROOT / "locales/zh-TW/book/14-帳號與資訊安全.md").read_text(encoding="utf-8"),
        )
        self.assertIn(
            "[第23章文章目錄](ch23/README.md)",
            (audit.ROOT / "locales/zh-TW/book/23-學習技能與職涯發展.md").read_text(encoding="utf-8"),
        )
        for number, filename, title, link in (
            ("7", "07-失業與生活困難時的支持.md", "失業與生活支持", "ch07/README.md"),
            ("15", "15-租屋與買房.md", "租屋、購屋與房貸", "ch15/README.md"),
            ("19", "19-在職離職與職業災害.md", "勞動權益、職災與離職", "ch19/README.md"),
        ):
            page = (audit.ROOT / "locales/zh-TW/book" / filename).read_text(encoding="utf-8")
            self.assertEqual(page, f"# 第{number}章：{title}\n\n本章文章依主題整理，請從[第{number}章文章目錄]({link})開始閱讀。\n")

    def test_audit_validates_registered_reader_copy_cleanup_edges(self):
        result = current_audit_report()
        self.assertGreater(result["summary"].get("reader_copy_cleanups", 0), 0)
        self.assertFalse(result["summary"]["publication_ready"])

    def test_substantive_review_edge_survives_squashed_reader_metadata_cleanup(self):
        root = audit.ROOT
        register = audit.load(root, "localization/retroactive-review-register-20261019.json")
        record = next(
            row for row in register["substantive_rechecks"]
            if row.get("id") == "TW-24-014" and row.get("reviewed_at") == "2026-11-22"
        )
        current = next(
            item for item in audit.load(root, "localization/tw-edition/runtime.json")["items"]
            if item.get("id") == "TW-24-014"
        )
        cleanup = audit._reader_copy_cleanup_for(root, "TW-24-014", record["after_sha256"])
        self.assertIsNotNone(cleanup)
        self.assertEqual(cleanup["transform"], "reader_copy_cleanup_v4")
        self.assertEqual(cleanup["before_sha256"], cleanup["after_sha256"])

        edge = next(
            (old, new, edge_record)
            for old, new, edge_record in audit._historical_recheck_edges(root, "TW-24-014")
            if edge_record == record
        )
        old, reviewed, edge_record = edge
        self.assertEqual(edge_record, record)
        self.assertEqual(
            hashlib.sha256(reviewed["body"].encode("utf-8")).hexdigest(),
            record["after_sha256"],
        )
        self.assertEqual(audit._substantive_recheck_item(root, record, current), reviewed)
        self.assertTrue(audit.documented_revision(old, reviewed, record))

    def test_all_existing_and_future_core_and_navigation_are_included(self):
        result = current_audit_report()
        root = audit.ROOT
        manifest = json.loads((root / "localization/manifest.json").read_text(encoding="utf-8"))
        runtime = json.loads((root / "localization/tw-edition/runtime.json").read_text(encoding="utf-8"))
        current = {e["id"] for e in manifest["entries"]}
        tracked = {e["id"] for e in result["core"]}
        self.assertEqual(tracked, current)
        self.assertEqual(len(tracked), len(result["core"]))
        self.assertEqual(
            {i["id"] for i in runtime["items"] if i["id"].startswith("TW-NAV-")},
            {i["id"] for i in result["navigation"]},
        )
        self.assertEqual(
            result["summary"]["published_core_retroactively_screened"],
            sum(e["status"] == "verified" for e in manifest["entries"]),
        )
        self.assertFalse(result["summary"]["publication_ready"])

    def test_prior_verified_status_never_automatically_certifies_new_standard(self):
        result = current_audit_report()
        for page in result["core"]:
            if page["prior_status"] == "verified":
                self.assertEqual(
                    page["new_standard_review"],
                    "pending_substantive_taiwan_context_and_frequency_recheck",
                )
                self.assertIn("content_sha256", page)
            else:
                self.assertEqual(page["new_standard_review"], "not_published_research_pending")
                self.assertNotIn("evidence_markers_only", page)
        for page in result["navigation"]:
            self.assertEqual(
                page["new_standard_review"],
                "pending_substantive_taiwan_context_and_frequency_recheck",
            )

    def test_heuristic_is_a_marker_not_an_incidence_certificate(self):
        sample = "臺灣2025年官方統計資料顯示，2025年事件100件，但母數未知。"
        marks = audit.cues(sample)
        self.assertTrue(marks["frequency_term_marker"])
        self.assertTrue(marks["tw_context_marker"])
        self.assertTrue(marks["statistic_year_marker"])
        # 只有審閱者取得該年該地的母數與統計定義才可提供真正發生率。

    def test_review_date_or_medical_number_is_not_a_frequency_claim(self):
        markers = audit.cues("臺灣急救先撥119。AI輔助查閱2026-10-19。")
        self.assertTrue(markers["tw_context_marker"])
        self.assertFalse(markers["frequency_term_marker"])
        self.assertFalse(markers["statistic_year_marker"])
        self.assertFalse(markers["numeric_claim_marker"])

    def test_critical_event_prioritization_is_independent_of_frequency(self):
        self.assertEqual(audit.risk(13, "TW-13-001"), "P0")
        self.assertEqual(audit.risk(1, "TW-01-001"), "P0")
        self.assertEqual(audit.risk(14, "TW-14-001"), "P2")
        self.assertEqual(audit.risk(None, "TW-NAV-010"), "P0")


if __name__ == "__main__":
    unittest.main()
