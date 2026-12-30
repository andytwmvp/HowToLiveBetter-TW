"""逐題保留有用海外研究，補回台灣職安長期暴露及追蹤檢查。"""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import git_history

from ci_language_policy import audit_drafts
from retroactive_audit import validate_recheck_history
from review_contract import validate_runtime
from reader_copy_test_support import snapshot_before_later_review

BASE = "a2a67de4ba40d345e239c7ca48656cb13a1986e5"
BATCH = "localization/topic-fidelity-fraud-osh-recheck-20261114.json"
REGISTER = "localization/retroactive-review-register-20261019.json"
SOURCE_FILE = "localization/tw-edition/sources/topic-fidelity-fraud-osh-recheck-20261114.json"
ITEMS = ("TW-17-004", "TW-19-009", "TW-19-010")


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class TopicFidelityFraudOshRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = {entry["id"]: entry for entry in read("localization/manifest.json")["entries"]}
        cls.reviews = {item_id: read(f"localization/reviews/{item_id}.json") for item_id in ITEMS}
        cls.register = read(REGISTER)
        cls.batch = read(BATCH)

    def test_reviews_are_hash_bound_and_append_only(self):
        for item_id in ITEMS:
            with self.subTest(item_id=item_id):
                target = self.items[item_id]["target_path"]
                before_body = git_bytes(BASE, target)
                before_review = git_bytes(BASE, f"localization/reviews/{item_id}.json")
                snapshot = snapshot_before_later_review(self, item_id, "2026-11-14")
                body = snapshot["item"]["body"].encode()
                review = snapshot["review"]
                record = next(
                    row for row in reversed(self.register["substantive_rechecks"])
                    if row["id"] == item_id and row["reviewed_at"] == "2026-11-14"
                )
                item = next(row for row in self.batch["items"] if row["id"] == item_id)
                self.assertEqual(git_history.rewritten_revision(record["prior_revision"]), BASE)
                self.assertEqual(record["before_sha256"], sha(before_body))
                self.assertEqual(record["previous_body"].encode("utf-8"), before_body)
                self.assertEqual(record["prior_review_sha256"], sha(before_review))
                self.assertEqual(record["after_sha256"], sha(body))
                self.assertEqual(item["after_sha256"], sha(body))
                self.assertEqual(item["review_sha256"], sha((ROOT / f"localization/reviews/{item_id}.json").read_bytes()))
                self.assertEqual(review["target_sha256"], sha(body))
                self.assertEqual(review["source_reviewed_sha256"], sha(body))
                self.assertEqual(review["source_checks"], record["source_checks"])
                self.assertEqual(review["source_ids"], snapshot["item"]["source_ids"])
                self.assertEqual(snapshot["manifest"]["sources"], snapshot["item"]["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(set(snapshot["item"]["source_ids"]) - set(self.sources), set())
                body_urls = set(re.findall(r"\]\((https://[^)]+)\)", body.decode("utf-8")))
                registered_urls = {self.sources[key]["url"] for key in snapshot["item"]["source_ids"]}
                self.assertEqual(body_urls, registered_urls)
                validate_recheck_history(ROOT, record, snapshot["item"], rechecked_item=snapshot["item"])

    def test_foreign_fraud_research_is_scoped_and_not_used_as_taiwan_rate(self):
        body = self.items["TW-17-004"]["body"]
        review = self.reviews["TW-17-004"]
        self.assertIn("我現在不決定，會自己查證後再回覆", body)
        self.assertIn("116名65至85歲成人及115名30至40歲成人", body)
        self.assertIn("511人接到後續模擬電話詐騙", body)
        self.assertIn("沒有實際付款或財損", body)
        self.assertIn("不代表台灣受騙率", body)
        self.assertIn("不必把是否決定交由家人代替", body)
        self.assertEqual(len(review["statistics_assessed"]), 3)
        self.assertIn("未測試文中建議句", review["statistics_assessed"][1]["limitations"])
        self.assertIsNone(review["statistics_assessed"][0]["denominator"])

    def test_occupational_followup_is_limited_to_listed_work_and_approved_claims(self):
        body = self.items["TW-19-009"]["body"]
        self.assertIn("附表二所列追蹤檢查作業", body)
        self.assertIn("加保年資連續滿1年", body)
        self.assertIn("離職或退保後", body)
        self.assertIn("先向勞保局提出申請並等審查", body)
        self.assertIn("不是每位離職或轉職者都有的「離職健檢」", body)
        self.assertIn("2028-01-01", body)
        self.assertEqual(self.reviews["TW-19-009"]["taiwan_context_assessment"]["decision"],
                         "preserve_original_health_topic_with_taiwan_exposure_and_followup")

    def test_workplace_article_restores_chronic_topic_and_keeps_immediate_exit_rule(self):
        body = self.items["TW-19-010"]["body"]
        review = self.reviews["TW-19-010"]
        self.assertIn("長期接觸粉塵、噪音、溶劑或化學品", body)
        self.assertIn("第18條的自行停工退避權，適用於有立即發生危險之虞", body)
        for criterion in ("死亡", "罹災3人以上", "至少1人需住院治療", "中央主管機關另行公告"):
            self.assertIn(criterion, body)
        self.assertIn("未經司法機關或勞動檢查機構許可，不得移動或破壞現場", body)
        osh_act_check = next(
            check for check in review["source_checks"]
            if check["url"] == "https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=N0060001"
        )
        self.assertIn("第37條第2項限定", osh_act_check["claim"])
        self.assertIn("罹災人數3人以上", osh_act_check["supporting_passage"])
        self.assertIn("第39條允許工作者", review["taiwan_context_assessment"]["legal_status"])
        self.assertIn("全產業重大職災死亡193人，其中營造業102人", body)
        self.assertIn("營造業死亡事故約62%屬墜落", body)
        self.assertIn("走訪60家事業單位", body)
        self.assertIn("305名粉塵作業勞工", body)
        self.assertIn("4人經評估有疑似與工作相關的肺部健康異常", body)
        self.assertIn("不能據此計算台灣矽肺症盛行率", body)
        self.assertIn("osha_2026h1_fatality_stats", review["retired_sources"][0]["id"])
        self.assertEqual(review["retired_sources"][0]["replacement_ids"], ["osha_2026q3_fatality_stats"])

    def test_policy_batch_and_live_coverage_counts_are_consistent(self):
        policy = (ROOT / "localization/TAIWAN_REUSE_POLICY.md").read_text(encoding="utf-8")
        self.assertIn("### 逐題篩選順序與正文去留", policy)
        self.assertIn("不要從「這個資料是外國的」直接跳到保留或刪除", policy)
        self.assertIn("不設單一分數或「海外研究一律收錄」規則", policy)
        self.assertIn("每一題都要重新判斷", policy)
        before = self.batch["counts_before"]
        after = self.batch["counts_after"]
        baseline_coverage = json.loads(git_bytes(BASE, "localization/tw-edition/coverage.json"))
        baseline_runtime = json.loads(git_bytes(BASE, "localization/tw-edition/runtime.json"))
        baseline_register = json.loads(git_bytes(BASE, REGISTER))
        source_bundle = f"localization/tw-edition/sources/{Path(SOURCE_FILE).name}"
        source_bundle_existed = subprocess.run(
            ["git", "cat-file", "-e", f"{BASE}:{source_bundle}"], cwd=ROOT, capture_output=True
        ).returncode == 0
        self.assertEqual(before["runtime_items"], len(baseline_runtime["items"]))
        self.assertEqual(before["runtime_sources"], len(baseline_runtime["sources"]))
        self.assertEqual(before["source_registry"], baseline_coverage["registry_sources"])
        self.assertEqual(before["review_rechecks"], len(baseline_register["substantive_rechecks"]))
        self.assertEqual(before["coverage_json_files"], baseline_coverage["json_files_checked"])
        self.assertEqual(before["publication_completed_entries"], baseline_coverage["publication_completed_entries"])
        self.assertEqual(before["publication_ready"], baseline_coverage["publication_ready"])

        expected_after = dict(before)
        expected_after["runtime_sources"] += len(self.batch["new_source_ids"])
        expected_after["source_registry"] += len(self.batch["new_source_ids"])
        expected_after["review_rechecks"] += len(self.batch["items"])
        expected_after["coverage_json_files"] += 1 + int(not source_bundle_existed)
        self.assertEqual(after, expected_after)
        self.assertFalse(after["publication_ready"])

        coverage = read("localization/tw-edition/coverage.json")
        self.assertEqual(coverage, audit_drafts())
        self.assertGreaterEqual(len(self.runtime["items"]), after["runtime_items"])
        self.assertGreaterEqual(len(self.runtime["sources"]), after["runtime_sources"])
        self.assertGreaterEqual(coverage["registry_sources"], after["source_registry"])
        self.assertGreaterEqual(len(self.register["substantive_rechecks"]), after["review_rechecks"])
        self.assertGreaterEqual(coverage["json_files_checked"], after["coverage_json_files"])
        self.assertGreaterEqual(coverage["publication_completed_entries"], after["publication_completed_entries"])
        self.assertFalse(coverage["publication_ready"])
        catalog = read(SOURCE_FILE)["sources"]
        self.assertEqual(len(catalog), len(self.batch["new_source_ids"]))
        self.assertEqual({row[0] for row in catalog}, set(self.batch["new_source_ids"]))

    def test_retired_stat_source_object_is_unchanged(self):
        old_runtime = json.loads(git_bytes(BASE, "localization/tw-edition/runtime.json"))
        old_sources = {source["id"]: source for source in old_runtime["sources"]}
        retired = next(r for r in self.register["substantive_rechecks"] if r["id"] == "TW-19-010" and r["reviewed_at"] == "2026-11-14")["retired_sources"][0]
        old = old_sources[retired["id"]]
        self.assertEqual(self.sources[retired["id"]], old)
        self.assertEqual(retired["prior_source_sha256"], sha(json.dumps(old, ensure_ascii=False, sort_keys=True).encode("utf-8")))
        self.assertFalse(self.batch["counts_after"]["publication_ready"])


if __name__ == "__main__":
    unittest.main()
