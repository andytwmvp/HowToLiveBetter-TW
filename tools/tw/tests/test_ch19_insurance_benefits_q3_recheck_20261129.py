"""第19章職災死亡統計更新與給付規則再審契約。"""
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

from review_contract import validate_runtime
import retroactive_audit as audit
from retroactive_audit import validate_recheck_history


BASE = "1845d77a74bf0f72c640a055d26ef787b6cd6c95"
DATE = "2026-11-29"
DUE = "2027-02-28"
ITEM_ID = "TW-19-015"
BATCH = "localization/ch19-insurance-benefits-q3-recheck-20261129.json"
BUNDLE = "localization/tw-edition/sources/ch19-insurance-benefits-q3-recheck-20261129.json"
REGISTER = "localization/retroactive-review-register-20261019.json"
BODY_PATH = "locales/zh-TW/book/ch19/TW-19-015.md"
REVIEW_PATH = f"localization/reviews/{ITEM_ID}.json"
NEW_SOURCE_IDS = (
    "osha_2026q3_fatality_stats_methodology",
    "mol_disaster_insurance_effective_20220501",
)
SOURCE_IDS = (
    "injurycoverage",
    "ch19_lsa",
    "bli_injury_death_benefit_20261025",
    "osha_2026q3_fatality_stats",
    *NEW_SOURCE_IDS,
    "ch19_lsa_death_disability_compensation_20261025",
    "ch19_lsa_compensation_limitation_20261025",
    "ch19_disaster_insurance_art90_20261025",
)
RETIRED_SOURCE_ID = "osha_2026h1_fatality_stats"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def at_revision(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def batch_snapshot_revision(row):
    """Locate the immutable batch tree if a later review changes the live item."""
    live_matches = (
        digest((ROOT / BODY_PATH).read_bytes()) == row["after_sha256"]
        and digest((ROOT / REVIEW_PATH).read_bytes()) == row["review_sha256"]
    )
    needle = f'"source_bundle_path": "{BUNDLE}"'
    revisions = subprocess.check_output(
        ["git", "log", "--all", "--format=%H", "--reverse", "-S", needle, "--", REGISTER],
        cwd=ROOT,
        text=True,
    ).splitlines()
    for revision in revisions:
        snapshot_register = json.loads(at_revision(revision, REGISTER))
        rows = [
            item for item in snapshot_register["substantive_rechecks"]
            if item["id"] == row["id"]
            and item["reviewed_at"] == row["reviewed_at"]
            and item["source_bundle_path"] == BUNDLE
        ]
        if rows == [row] and (
            digest(at_revision(revision, BODY_PATH)) == row["after_sha256"]
            and digest(at_revision(revision, REVIEW_PATH)) == row["review_sha256"]
        ):
            return revision
    if live_matches:
        return None
    raise AssertionError(f"找不到批次 {BUNDLE} 的歷史正文與 review 快照")


def snapshot_bytes(revision, path):
    return (ROOT / path).read_bytes() if revision is None else at_revision(revision, path)


def digest_json(value):
    return digest(json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8"))


class Ch19InsuranceBenefitsQ3RecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live_runtime = validate_runtime()
        cls.live_sources = {row["id"]: row for row in cls.live_runtime["sources"]}
        cls.batch = read(BATCH)
        cls.row = cls.batch["items"][0]
        cls.snapshot_revision = batch_snapshot_revision(cls.row)
        cls.runtime = json.loads(snapshot_bytes(cls.snapshot_revision, "localization/tw-edition/runtime.json"))
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.manifest = {
            row["id"]: row for row in json.loads(
                snapshot_bytes(cls.snapshot_revision, "localization/manifest.json")
            )["entries"]
        }
        cls.review_bytes = snapshot_bytes(cls.snapshot_revision, REVIEW_PATH)
        cls.review = json.loads(cls.review_bytes)
        cls.register = read(REGISTER)
        cls.register_snapshot = json.loads(snapshot_bytes(cls.snapshot_revision, REGISTER))
        cls.coverage = json.loads(snapshot_bytes(cls.snapshot_revision, "localization/tw-edition/coverage.json"))
        cls.bundle = read(BUNDLE)
        cls.body_bytes = snapshot_bytes(cls.snapshot_revision, BODY_PATH)
        cls.body = cls.body_bytes.decode("utf-8")

    def test_append_only_hash_source_and_runtime_contracts(self):
        baseline_runtime = json.loads(at_revision(BASE, "localization/tw-edition/runtime.json"))
        baseline_manifest = json.loads(at_revision(BASE, "localization/manifest.json"))
        baseline_review_bytes = at_revision(BASE, REVIEW_PATH)
        baseline_review = json.loads(baseline_review_bytes)
        baseline_register = json.loads(at_revision(BASE, REGISTER))
        baseline_coverage = json.loads(at_revision(BASE, "localization/tw-edition/coverage.json"))
        baseline_sources = {row["id"]: row for row in baseline_runtime["sources"]}
        baseline_item = next(row for row in baseline_runtime["items"] if row["id"] == ITEM_ID)
        baseline_entry = next(row for row in baseline_manifest["entries"] if row["id"] == ITEM_ID)
        current = self.items[ITEM_ID]
        entry = self.manifest[ITEM_ID]
        row = self.row
        body_sha = digest(self.body_bytes)

        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual((self.batch["reviewed_at"], self.batch["review_due_at"]), (DATE, DUE))
        self.assertEqual(self.batch["items"], [row])
        self.assertEqual(row["before_sha256"], digest(baseline_item["body"].encode("utf-8")))
        self.assertEqual(row["previous_body"], baseline_item["body"])
        self.assertEqual(row["prior_review_sha256"], digest(baseline_review_bytes))
        self.assertEqual(row["after_sha256"], body_sha)
        self.assertEqual(row["review_sha256"], digest(self.review_bytes))
        self.assertEqual(row["status"], "ai_source_rechecked_professional_pending")
        self.assertEqual(current["body"], self.body)
        self.assertEqual(current["source_ids"], list(SOURCE_IDS))
        self.assertEqual(current["reviewed_at"], DATE)
        self.assertEqual(current["review_due_at"], DUE)
        self.assertEqual(self.review["target_sha256"], body_sha)
        self.assertEqual(self.review["source_reviewed_sha256"], body_sha)
        self.assertEqual(self.review["source_checks"], row["source_checks"])
        self.assertEqual(self.review["prior_review_sha256"], digest(baseline_review_bytes))
        self.assertEqual(entry["sources"], list(SOURCE_IDS))
        self.assertEqual(entry["verified_at"], DATE)
        self.assertEqual(row["previous_source_ids"], baseline_item["source_ids"])
        self.assertEqual(row["prior_source_checks"], baseline_review["source_checks"])

        self.assertEqual(
            self.register_snapshot["substantive_rechecks"][:len(baseline_register["substantive_rechecks"])],
            baseline_register["substantive_rechecks"],
        )
        baseline_copy_edits = baseline_register["reader_copy_cleanups"]
        current_copy_edits = self.register_snapshot["reader_copy_cleanups"]
        self.assertEqual(current_copy_edits[:len(baseline_copy_edits)], baseline_copy_edits)
        self.assertEqual(
            [item for item in self.register["substantive_rechecks"] if item == row], [row]
        )
        if self.snapshot_revision is None:
            validate_recheck_history(ROOT, row, current)

        self.assertEqual(set(self.sources) - set(baseline_sources), set(NEW_SOURCE_IDS))
        for source_id, old_source in baseline_sources.items():
            self.assertEqual(self.sources[source_id], old_source)
        self.assertEqual(set(NEW_SOURCE_IDS) - set(self.live_sources), set())
        self.assertEqual(git_history.rewritten_revision(self.bundle["baseline_main_sha"]), BASE)
        self.assertEqual(self.bundle["checked_at"], DATE)
        self.assertEqual({source[0] for source in self.bundle["sources"]}, set(NEW_SOURCE_IDS))
        self.assertEqual(row["source_bundle_sha256"], digest((ROOT / BUNDLE).read_bytes()))
        self.assertEqual(self.review["source_bundle_sha256"], row["source_bundle_sha256"])

        retired = {item["id"]: item for item in row["retired_sources"]}
        self.assertEqual(set(retired), {RETIRED_SOURCE_ID})
        self.assertNotIn(RETIRED_SOURCE_ID, current["source_ids"])
        self.assertEqual(retired[RETIRED_SOURCE_ID]["disposition"], "replaced")
        self.assertEqual(retired[RETIRED_SOURCE_ID]["replacement_ids"], ["osha_2026q3_fatality_stats"])
        self.assertEqual(
            retired[RETIRED_SOURCE_ID]["prior_source_sha256"],
            digest_json(baseline_sources[RETIRED_SOURCE_ID]),
        )

        urls = {self.sources[source_id]["url"] for source_id in SOURCE_IDS}
        body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", self.body))
        check_urls = {check["url"] for check in row["source_checks"]}
        self.assertEqual(body_urls, urls)
        self.assertEqual(check_urls, urls)
        self.assertEqual({check["source_id"] for check in row["source_checks"]}, set(SOURCE_IDS))
        self.assertNotIn(self.sources[RETIRED_SOURCE_ID]["url"], body_urls)
        for check in row["source_checks"]:
            self.assertGreaterEqual(len(check["supporting_passage"]), 50)
            self.assertIn("非逐字引文", check["supporting_passage"])
            self.assertNotIn(check["claim"], check["supporting_passage"])
            self.assertTrue(check["retrieval_method"].strip())

        self.assertEqual(self.batch["counts_before"]["runtime_sources"], len(baseline_runtime["sources"]))
        self.assertEqual(self.batch["counts_before"]["source_registry"], baseline_coverage["registry_sources"])
        self.assertEqual(self.batch["counts_before"]["json_files_checked"], baseline_coverage["json_files_checked"])
        self.assertEqual(self.batch["counts_before"]["substantive_rechecks"], len(baseline_register["substantive_rechecks"]))
        self.assertEqual(self.batch["counts_after"]["runtime_sources"], len(baseline_runtime["sources"]) + 2)
        self.assertEqual(self.batch["counts_after"]["source_registry"], baseline_coverage["registry_sources"] + 2)
        self.assertEqual(self.batch["counts_after"]["json_files_checked"], baseline_coverage["json_files_checked"] + 2)
        self.assertEqual(self.batch["counts_after"]["substantive_rechecks"], len(baseline_register["substantive_rechecks"]) + 1)
        self.assertEqual(self.coverage["registry_sources"], self.batch["counts_after"]["source_registry"])
        self.assertEqual(self.coverage["json_files_checked"], self.batch["counts_after"]["json_files_checked"])
        self.assertEqual(self.coverage["publication_completed_entries"], baseline_coverage["publication_completed_entries"])
        self.assertFalse(self.coverage["publication_ready"])

    def test_q3_death_count_and_denominator_limits_are_correct(self):
        statistic = self.row["statistics_assessed"][0]
        self.assertEqual(statistic["numerator"], 193)
        self.assertIsNone(statistic["denominator"])
        self.assertIn("2026-01-01", statistic["period"])
        self.assertIn("2026-09-30", statistic["period"])
        self.assertIn("勞動檢查機構", statistic["event_definition"])
        self.assertIn("分母", statistic["denominator_definition"])
        self.assertIn("工作者人數或工時分母", statistic["limitations"])
        self.assertIn("全國重大職災死亡193人", self.body)
        self.assertIn("營造業102人", self.body)
        self.assertIn("沒有工作者人數或工時分母", self.body)
        self.assertIn("不是全部職業死亡", self.body)
        self.assertNotIn("重大職災死亡109人", self.body)
        self.assertNotIn("營造業58人", self.body)

    def test_reader_limits_are_canonically_normalized_from_review_evidence(self):
        prior_runtime = json.loads(at_revision(self.row["prior_revision"], "localization/tw-edition/runtime.json"))
        prior_item = next(row for row in prior_runtime["items"] if row["id"] == ITEM_ID)
        current_item = self.items[ITEM_ID]

        normalized, _ = audit.normalize_reader_item_v5({
            "id": ITEM_ID,
            "limits": " ".join(self.row["limits"]),
        })
        self.assertEqual(current_item["limits"], normalized["limits"])
        self.assertNotIn("AI輔助", current_item["limits"])
        self.assertNotIn("本文不取代法律諮詢", current_item["limits"])
        self.assertTrue(audit.documented_revision(prior_item, current_item, self.row))

        altered = dict(current_item, limits=current_item["limits"] + " 未經來源支持的額外限制。")
        self.assertFalse(audit.documented_revision(prior_item, altered, self.row))

    def test_law_transitions_and_professional_review_status_are_scoped(self):
        self.assertIn("2022年5月1日施行", self.body)
        self.assertIn("若勞工保險被保險人的職災傷病、失能或死亡事故在施行前發生", self.body)
        self.assertIn("尚未申請且依舊法請求權時效尚未完成", self.body)
        self.assertIn("經核付後不得變更", self.body)
        self.assertIn("2009年1月1日勞工保險年金制度施行前", self.body)
        self.assertEqual(self.review["professional_review"]["status"], "pending")
        self.assertFalse(self.review["professional_review"]["obtained"])
        self.assertFalse(self.batch["publication_ready"])
        self.assertNotRegex(self.body, r"(?:本批|本次再審|AI來源實質再審|專業審閱仍待取得|\bPR\s*#|CI\s*(?:成功|通過))")


if __name__ == "__main__":
    unittest.main()
