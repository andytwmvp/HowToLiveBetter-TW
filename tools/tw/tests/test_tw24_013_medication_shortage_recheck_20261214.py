"""TW-24-013 處方藥供應與接續領藥的實質再審契約。"""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
import retroactive_audit as audit
from retroactive_audit import normalize_reader_item_v5
from review_contract import ROOT, validate_runtime

BASE = "7bb48657add2dd6076d59b6c56164501f6030fbf"
DATE = "2026-12-14"
DUE = "2027-03-14"
ITEM_ID = "TW-24-013"
ARTICLE_PATH = "locales/zh-TW/book/ch24/TW-24-013.md"
REVIEW_PATH = "localization/reviews/TW-24-013.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
BATCH_PATH = "localization/medication-access-recheck-20261214.json"
BUNDLE_PATH = "localization/tw-edition/sources/medication-access-recheck-20261214.json"
NEW_SOURCE_IDS = {
    "tw24_mohw_medicine_supply_hub_20261214",
    "tw24_nhi_medical_rules_20261214",
    "tw24_nhi_pharmacy_contract_20261214",
    "tw24_pharmacists_act_20261214",
    "tw24_pharmacists_act_history_20261214",
}
REUSED_SOURCE_IDS = {"tw02_nfa_emergency_119"}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


class TW24013MedicationShortageRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = {entry["id"]: entry for entry in read_json("localization/manifest.json")["entries"]}
        cls.review = read_json(REVIEW_PATH)
        cls.register = read_json(REGISTER_PATH)
        cls.batch = read_json(BATCH_PATH)
        cls.bundle = read_json(BUNDLE_PATH)
        cls.item = cls.items[ITEM_ID]
        cls.batch_item = cls.batch["items"][0]
        cls.history = [row for row in cls.register["substantive_rechecks"]
                       if row.get("id") == ITEM_ID and row.get("reviewed_at") == DATE]
        cls.row = cls.history[0]
        cls.baseline_register = json.loads(git_bytes(BASE, REGISTER_PATH).decode("utf-8"))
        cls.baseline_runtime = json.loads(
            git_bytes(BASE, "localization/tw-edition/runtime.json").decode("utf-8")
        )
        cls.baseline_review = json.loads(git_bytes(BASE, REVIEW_PATH).decode("utf-8"))
        cls.baseline_item = next(item for item in cls.baseline_runtime["items"] if item["id"] == ITEM_ID)

    def test_body_runtime_manifest_review_and_hashes_match(self):
        body_bytes = (ROOT / ARTICLE_PATH).read_bytes()
        body = body_bytes.decode("utf-8")
        body_sha = digest(body_bytes)
        self.assertEqual(body, self.item["body"])
        self.assertEqual(body_sha, self.review["target_sha256"])
        self.assertEqual(body_sha, self.review["after_sha256"])
        self.assertEqual(body_sha, self.review["source_reviewed_sha256"])
        self.assertEqual(body_sha, self.row["after_sha256"])
        self.assertEqual(body_sha, self.batch_item["after_sha256"])
        self.assertEqual(self.item["title"], "處方藥暫時領不到時，先聯絡藥局和原處方院所")
        self.assertEqual(self.manifest[ITEM_ID]["target_path"], ARTICLE_PATH)
        self.assertEqual(self.manifest[ITEM_ID]["sources"], self.item["source_ids"])
        self.assertEqual(self.manifest[ITEM_ID]["verified_at"], DATE)
        self.assertEqual(self.item["review_status"], "source_checked")
        self.assertEqual(self.item["reviewed_at"], DATE)
        self.assertEqual(self.item["review_due_at"], DUE)
        self.assertEqual(self.review["review_due_at"], DUE)
        self.assertEqual(git_history.rewritten_revision(self.review["prior_revision"]), BASE)
        self.assertEqual(self.review["before_sha256"], digest(git_bytes(BASE, ARTICLE_PATH)))
        self.assertEqual(self.review["prior_review_sha256"], digest(git_bytes(BASE, REVIEW_PATH)))
        self.assertEqual(self.row["prior_review_sha256"], self.review["prior_review_sha256"])
        self.assertEqual(self.batch_item["previous_body"], git_bytes(BASE, ARTICLE_PATH).decode("utf-8"))
        self.assertEqual(self.batch_item["prior_source_checks"], self.baseline_review["source_checks"])
        self.assertEqual(self.review["prior_source_checks"], self.baseline_review["source_checks"])

    def test_sources_directly_support_article_and_old_source_history_is_preserved(self):
        source_ids = self.item["source_ids"]
        self.assertEqual(set(source_ids), NEW_SOURCE_IDS | REUSED_SOURCE_IDS)
        body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", self.item["body"]))
        self.assertEqual(body_urls, {self.sources[source_id]["url"] for source_id in source_ids})
        review_urls = {check["url"] for check in self.review["source_checks"]}
        self.assertEqual(review_urls, body_urls)
        self.assertEqual(self.review["source_checks"], self.row["source_checks"])
        self.assertTrue(all("非逐字" in check["supporting_passage"] and check["retrieval_method"]
                            for check in self.review["source_checks"]))

        bundle_sources = self.bundle["sources"]
        self.assertEqual({row[0] for row in bundle_sources}, NEW_SOURCE_IDS)
        for row in bundle_sources:
            source = self.sources[row[0]]
            self.assertEqual(row, [source["id"], source["title"], source["url"], source["supports"]])
        bundle_sha = digest((ROOT / BUNDLE_PATH).read_bytes())
        self.assertEqual(bundle_sha, self.batch["source_bundle_sha256"])
        self.assertEqual(bundle_sha, self.batch_item["source_bundle_sha256"])
        self.assertEqual(bundle_sha, self.review["source_bundle_sha256"])
        self.assertEqual(bundle_sha, self.row["source_bundle_sha256"])
        self.assertEqual(self.review["source_records_reused"], sorted(REUSED_SOURCE_IDS))
        self.assertEqual(set(self.bundle["reused_source_ids"]), REUSED_SOURCE_IDS)

        baseline_sources = {source["id"]: source for source in self.baseline_runtime["sources"]}
        retired = {source["id"]: source for source in self.row["retired_sources"]}
        self.assertEqual(set(self.baseline_item["source_ids"]) - set(source_ids), set(retired))
        for source_id, record in retired.items():
            self.assertEqual(self.sources[source_id], baseline_sources[source_id])
            old_sha = digest(json.dumps(baseline_sources[source_id], ensure_ascii=False,
                                       sort_keys=True).encode("utf-8"))
            self.assertEqual(record["prior_source_sha256"], old_sha)
        allergy = retired["ch13_ana_hch"]
        self.assertEqual(allergy["disposition"], "claim_removed_from_scope")
        self.assertEqual(allergy["replacement_ids"], [])

    def test_taiwan_flow_frequency_and_legal_dates_are_explicit(self):
        body = self.item["body"]
        self.assertEqual(
            self.item["question"],
            "我已理解「處方藥暫時領不到時，先聯絡藥局和原處方院所」的臺灣適用條件、費用、來源與例外嗎？",
        )
        for phrase in (
            "全民健康保險醫療辦法》第6條",
            "全民健康保險醫療辦法》第23條",
            "全民健康保險醫療辦法》第26條",
            "藥師法》第17條",
            "可詢問是否能轉介",
            "三日內",
            "末次調劑的用藥末日",
            "自同年6月1日施行",
            "2018年4月27日",
            "嚴重全身過敏反應指引",
            "目前沒有找到以全體處方病人為分母",
            "不能互相換算",
            "2026年12月4日",
        ):
            self.assertIn(phrase, body)
        self.assertNotIn("第15條", body)
        self.assertNotIn("雙通道", body)
        self.assertIn("2018-06-01施行", " ".join(x["effective_at"] for x in self.row["legal_temporal_checks"]))
        self.assertIn("2018-04-27", " ".join(x["published_at"] for x in self.row["legal_temporal_checks"]))
        self.assertNotRegex(body, r"(?:批次摘要|AI來源再審|專業審閱待取得|內部審查|本次.{0,12}(?:AI|審查|再審|核對))")

        stat = self.review["statistics_assessed"][0]
        for field in ("period", "geographic_scope", "population", "numerator", "denominator",
                      "event_definition", "data_type", "limitations", "accessed_at", "source_id"):
            self.assertTrue(stat.get(field), field)
        self.assertIn("未估算", stat["unit"])
        self.assertEqual(self.row["legal_temporal_checks"], self.batch_item["legal_temporal_checks"])
        self.assertTrue(any("2018-06-01施行" in row["effective_at"]
                            for row in self.row["legal_temporal_checks"]))
        self.assertTrue(any("2018-04-27" in row["published_at"]
                            for row in self.row["legal_temporal_checks"]))
        self.assertTrue(self.review["professional_review"]["required"])
        self.assertFalse(self.review["professional_review"]["obtained"])
        self.assertEqual(self.review["professional_review"]["status"], "pending")
        self.assertFalse(self.batch["publication_ready"])
        self.assertEqual(self.review["question_change"], self.row["question_change"])
        self.assertEqual(self.batch_item["question_change"], self.row["question_change"])

        for link in re.findall(r"\]\((?!https?://)([^)]+\.md)(?:#[^)]*)?\)", body):
            self.assertTrue((ROOT / ARTICLE_PATH).parent.joinpath(link).resolve().is_file(), link)

    def test_reader_limits_keep_material_caveats_without_internal_review_status(self):
        reader_limits = []
        for limit in self.review["limits"]:
            normalized, _ = normalize_reader_item_v5({"id": ITEM_ID, "limits": limit})
            if normalized["limits"]:
                reader_limits.append(normalized["limits"])
        self.assertEqual(self.item["limits"], " ".join(reader_limits))
        self.assertIn("目前未取得全國一致事件定義", self.item["limits"])
        self.assertIn("整編至2026-12-04", self.item["limits"])
        self.assertNotIn("AI輔助", self.item["limits"])
        self.assertNotIn("專業審閱", self.item["limits"])

    def test_history_is_append_only_and_recheck_contract_holds(self):
        self.assertEqual(len(self.history), 1)
        self.assertEqual(self.register["substantive_rechecks"][:len(self.baseline_register["substantive_rechecks"])],
                         self.baseline_register["substantive_rechecks"])
        self.assertEqual(git_history.rewritten_revision(self.row["prior_revision"]), BASE)
        self.assertEqual(self.row["reviewed_at"], DATE)
        self.assertEqual(self.row["review_due_at"], DUE)
        self.assertEqual(self.row["status"], "ai_source_rechecked_professional_pending")
        audit.validate_recheck_history(ROOT, self.row, self.item, rechecked_item=self.item)

    def test_counts_match_refreshed_dynamic_coverage(self):
        coverage = read_json("localization/tw-edition/coverage.json")
        before = self.batch["counts_before"]
        after = self.batch["counts_after"]

        # This is a historical batch snapshot. Verify it against its exact
        # baseline and declared additions, then allow later batches to advance
        # the live counts without rewriting this record.
        baseline_coverage = json.loads(git_bytes(BASE, "localization/tw-edition/coverage.json"))
        baseline_register = json.loads(git_bytes(BASE, REGISTER_PATH))
        self.assertEqual(before["core_reviewed_entries"], baseline_coverage["core_reviewed_entries"])
        self.assertEqual(before["runtime_items"], len(self.baseline_runtime["items"]))
        self.assertEqual(before["runtime_sources"], len(self.baseline_runtime["sources"]))
        self.assertEqual(before["source_registry"], baseline_coverage["registry_sources"])
        self.assertEqual(before["json_files_checked"], baseline_coverage["json_files_checked"])
        self.assertEqual(before["substantive_rechecks"], len(baseline_register["substantive_rechecks"]))

        self.assertEqual(after["core_reviewed_entries"], before["core_reviewed_entries"])
        self.assertEqual(after["runtime_items"], before["runtime_items"])
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["source_registry"], before["source_registry"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["json_files_checked"], before["json_files_checked"] + 2)
        self.assertEqual(after["substantive_rechecks"], before["substantive_rechecks"] + 1)

        self.assertGreaterEqual(coverage["core_reviewed_entries"], after["core_reviewed_entries"])
        self.assertGreaterEqual(len(self.runtime["items"]), after["runtime_items"])
        self.assertGreaterEqual(len(self.runtime["sources"]), after["runtime_sources"])
        self.assertGreaterEqual(coverage["registry_sources"], after["source_registry"])
        self.assertGreaterEqual(coverage["json_files_checked"], after["json_files_checked"])
        self.assertGreaterEqual(len(self.register["substantive_rechecks"]), after["substantive_rechecks"])
        self.assertFalse(coverage["publication_ready"])
        self.assertFalse(after["publication_ready"])


if __name__ == "__main__":
    unittest.main()
