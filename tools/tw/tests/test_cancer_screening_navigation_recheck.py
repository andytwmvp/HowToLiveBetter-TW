"""臺灣癌症篩檢導航條目的歷史再審與數據界線。"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from retroactive_audit import validate_recheck_history
from review_contract import ROOT, publication_report, validate_runtime

BASE = "520a2e9c23718704d37a0cfea97ea5c3c824afef"
CURRENT_BASE = "a67f11ecfc85a254d6b28cf3b740f1a899a6863f"
IDS = {f"TW-NAV-{number:03d}" for number in range(4, 10)}


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class CancerScreeningNavigationRecheckTests(unittest.TestCase):
    def test_six_rechecks_match_runtime_hashes_and_prior_snapshot(self):
        runtime = validate_runtime()
        items = {item["id"]: item for item in runtime["items"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        register = load("localization/retroactive-review-register-20261019.json")
        rows_by_id = {
            key: [row for row in register["substantive_rechecks"] if row["id"] == key]
            for key in IDS
        }
        current_register = json.loads(subprocess.check_output(
            ["git", "show", f"{CURRENT_BASE}:localization/retroactive-review-register-20261019.json"],
            cwd=ROOT, text=True))
        self.assertEqual(
            register["substantive_rechecks"][:len(current_register["substantive_rechecks"])],
            current_register["substantive_rechecks"],
        )
        self.assertTrue(all(rows_by_id.values()))

        self.assertEqual(IDS, IDS & set(items))
        for key in IDS:
            item = items[key]
            review = load(f"localization/reviews/{key}.json")
            row = max(rows_by_id[key], key=lambda candidate: candidate["reviewed_at"])
            prior = json.loads(subprocess.check_output(
                ["git", "show", git_history.rewritten_git_object_spec(f"{row['prior_revision']}:localization/tw-edition/runtime.json")],
                cwd=ROOT, text=True))
            prior_item = next(candidate for candidate in prior["items"] if candidate["id"] == key)
            validate_recheck_history(ROOT, row, item)
            self.assertNotEqual(item["body"], prior_item["body"])
            self.assertEqual(row["before_sha256"], hashlib.sha256(
                prior_item["body"].encode("utf-8")).hexdigest())
            self.assertEqual(review["target_sha256"], hashlib.sha256(
                item["body"].encode("utf-8")).hexdigest())
            self.assertEqual({check["url"] for check in review["source_checks"]},
                             {sources[source_id]["url"] for source_id in item["source_ids"]})
            self.assertEqual(row["status"], "ai_source_rechecked_professional_pending")

        self.assertIn("taipei_screening", sources)
        baseline = json.loads(subprocess.check_output(
            ["git", "show", f"{CURRENT_BASE}:localization/tw-edition/runtime.json"],
            cwd=ROOT, text=True))
        old_sources = {source["id"]: source for source in baseline["sources"]}
        for source_id, source in old_sources.items():
            self.assertEqual(sources[source_id], source)

    def test_screening_intervals_symptom_followup_and_future_rule_are_distinguished(self):
        items = {item["id"]: item for item in validate_runtime()["items"]}
        cervical_30 = items["TW-NAV-006"]["body"]
        self.assertIn("每年可補助一次", cervical_30)
        self.assertIn("至少每3年接受一次", cervical_30)
        self.assertIn("不等於每年都需要檢查", cervical_30)
        self.assertIn("有症狀或過往異常者", items["TW-NAV-006"]["limits"])

        future = next(source for source in validate_runtime()["sources"]
                      if source["id"] == "hpa_preventive_service_rules_20261008")
        self.assertEqual(future["published_at"], "2026-10-08")
        self.assertEqual(future["effective_at"], "2027-01-01")
        evidence = load("localization/ch01-cancer-screening-navigation-recheck-20261026.json")
        self.assertIn("尚未生效", evidence["policy_dates"][0]["status_at_review"])
        self.assertIn("2027年1月1日", cervical_30)
        self.assertIn("2027年1月1日", items["TW-NAV-005"]["body"])
        hpv_body = items["TW-NAV-007"]["body"]
        self.assertIn("2026年現行服務表", hpv_body)
        self.assertIn("35至36、45至46或65至66", hpv_body)
        self.assertIn("2027年1月1日", hpv_body)
        for key in ("TW-NAV-005", "TW-NAV-006", "TW-NAV-007"):
            self.assertIn("難判重做", items[key]["body"])
            self.assertIn("跨院", items[key]["body"])
            self.assertIn("檢查紀錄結果表單", items[key]["body"])
            self.assertEqual(items[key]["reviewed_at"], "2026-12-01")
            self.assertEqual(items[key]["review_due_at"], "2027-02-28")
            self.assertIn("hpa_preventive_service_faq_20261201", items[key]["source_ids"])
            self.assertIn("hpa_preventive_service_rules_20261201", items[key]["source_ids"])
            self.assertIn("hpa_cervical_screening_service_20260911", items[key]["source_ids"])

        faq = next(source for source in validate_runtime()["sources"]
                   if source["id"] == "hpa_preventive_service_faq_20261201")
        self.assertEqual((faq["published_at"], faq["last_updated_at"]), ("2026-11-25", "2026-11-25"))
        rules = next(source for source in validate_runtime()["sources"]
                     if source["id"] == "hpa_preventive_service_rules_20261201")
        self.assertEqual((rules["published_at"], rules["last_updated_at"], rules["effective_at"]),
                         ("2026-10-08", "2026-11-25", "2027-01-01"))
        self.assertEqual(faq["accessed_at"], "2026-12-01")
        self.assertEqual(rules["accessed_at"], "2026-12-01")
        self.assertEqual(items["TW-NAV-007"]["review_due_at"], "2027-02-28")

    def test_december_rechecks_append_and_bind_current_source_checks(self):
        runtime = validate_runtime()
        items = {item["id"]: item for item in runtime["items"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        evidence = load("localization/ch01-cervical-screening-navigation-recheck-20261201.json")
        bundle_path = "localization/tw-edition/sources/ch01-cervical-screening-navigation-recheck-20261201.json"
        bundle = load(bundle_path)
        register = load("localization/retroactive-review-register-20261019.json")
        baseline_register = json.loads(subprocess.check_output(
            ["git", "show", f"{CURRENT_BASE}:localization/retroactive-review-register-20261019.json"],
            cwd=ROOT, text=True))
        # Select this batch by its unique evidence bundle. Later append-only reviews may
        # already follow it in the register, so the batch must not be defined as the tail.
        new_rows = [row for row in register["substantive_rechecks"]
                    if row.get("source_bundle_path") == bundle_path]
        baseline_batch_rows = [row for row in baseline_register["substantive_rechecks"]
                               if row.get("source_bundle_path") == bundle_path]

        self.assertEqual(git_history.rewritten_revision(evidence["baseline_main_sha"]), CURRENT_BASE)
        self.assertEqual(baseline_batch_rows, [])
        self.assertEqual({row["id"] for row in evidence["items"]},
                         {"TW-NAV-005", "TW-NAV-006", "TW-NAV-007"})
        self.assertEqual({row["id"] for row in new_rows},
                         {"TW-NAV-005", "TW-NAV-006", "TW-NAV-007"})
        self.assertTrue(all(git_history.rewritten_revision(row["prior_revision"]) == CURRENT_BASE for row in new_rows))
        self.assertEqual(git_history.rewritten_revision(bundle["baseline_main_sha"]), CURRENT_BASE)
        self.assertEqual(bundle["checked_at"], "2026-12-01")
        bundle_source_ids = [source[0] for source in bundle["sources"]]
        self.assertEqual(bundle_source_ids, [
            "hpa_preventive_service_faq_20261201",
            "hpa_preventive_service_rules_20261201",
        ])
        self.assertEqual(set(bundle["reused_source_ids"]), set(evidence["source_records_reused"]))
        self.assertEqual(set(bundle["reused_source_ids"]), {
            "hpa_cervical_screening_service_20260911",
            "hpa_cervical_followup_2026",
            "ch01_cancer_registry_2023_tables",
            "hpa_cancer_registry_latest_20261129",
            "hpa_cancer_screening_policy_2026",
        })
        self.assertEqual(bundle["updated_sources"], [])
        self.assertEqual(evidence["new_source_ids"], bundle_source_ids)
        self.assertEqual(evidence["updated_source_ids"], [])
        self.assertEqual(evidence["counts_after"]["runtime_sources"],
                         evidence["counts_before"]["runtime_sources"] + 2)
        self.assertEqual(evidence["counts_after"]["source_registry"],
                         evidence["counts_before"]["source_registry"] + 2)
        self.assertEqual(evidence["source_bundle_sha256"], hashlib.sha256(
            (ROOT / bundle_path).read_bytes()).hexdigest())
        self.assertTrue(evidence["professional_review_pending"])
        self.assertFalse(evidence["publication_ready"])

        baseline_runtime = json.loads(subprocess.check_output(
            ["git", "show", f"{CURRENT_BASE}:localization/tw-edition/runtime.json"],
            cwd=ROOT, text=True))
        baseline_sources = {source["id"]: source for source in baseline_runtime["sources"]}
        for source_id, before in baseline_sources.items():
            self.assertEqual(sources[source_id], before)
        for item_id in ("TW-NAV-005", "TW-NAV-006", "TW-NAV-007"):
            review = load(f"localization/reviews/{item_id}.json")
            self.assertEqual(review["source_bundle_sha256"], evidence["source_bundle_sha256"])
            self.assertEqual(review["source_reviewed_sha256"], review["target_sha256"])
            self.assertTrue(all(check["accessed_at"] == "2026-12-01"
                                for check in review["source_checks"]))
            self.assertEqual(items[item_id]["reviewed_at"], "2026-12-01")
            self.assertEqual(items[item_id]["review_due_at"], "2027-02-28")

        faq = sources["hpa_preventive_service_faq_20261201"]
        rules = sources["hpa_preventive_service_rules_20261201"]
        for row in bundle["sources"]:
            source = sources[row[0]]
            self.assertEqual(row, [source["id"], source["title"], source["url"], source["supports"]])
        self.assertEqual((faq["published_at"], faq["last_updated_at"]),
                         ("2026-11-25", "2026-11-25"))
        self.assertEqual((rules["published_at"], rules["last_updated_at"], rules["effective_at"]),
                         ("2026-10-08", "2026-11-25", "2027-01-01"))
        self.assertEqual((faq["accessed_at"], rules["accessed_at"]),
                         ("2026-12-01", "2026-12-01"))
        december_rows = {row["id"]: row for row in new_rows}
        for item_id in ("TW-NAV-006", "TW-NAV-007"):
            retired_ids = {source["id"] for source in december_rows[item_id]["retired_sources"]}
            self.assertIn("hpa_preventive_service_rules_20261008", retired_ids)
            self.assertNotIn("hpa_preventive_service_faq_20261125", retired_ids)
        self.assertNotIn(
            "hpa_preventive_service_rules_20261008",
            {source["id"] for source in december_rows["TW-NAV-005"]["retired_sources"]},
        )

        colorectal = items["TW-NAV-008"]
        for phrase in ("陰性仍按2年週期", "陽性應儘速接受大腸鏡", "即使最近篩檢陰性也要就醫"):
            self.assertIn(phrase, colorectal["limits"])
        family = items["TW-NAV-009"]
        for relative in ("父母", "兄弟姊妹", "子女"):
            self.assertIn(relative, family["body"])
        self.assertIn("優先由醫師評估全大腸鏡", family["limits"])

    def test_registry_counts_are_not_personal_risk_and_publication_stays_blocked(self):
        evidence = load("localization/ch01-cancer-screening-navigation-recheck-20261026.json")
        self.assertEqual(evidence["statistics"]["period"], "2023年（民國112年）新發侵襲癌登記")
        self.assertIn("不含原位癌", evidence["statistics"]["data_type"])
        self.assertIn("2000年世界標準人口", evidence["statistics"]["standardization"])
        measures = {row["site"]: row for row in evidence["statistics"]["measures"]}
        self.assertEqual(measures["乳房（女性）"]["numerator"], 17779)
        self.assertEqual(measures["乳房（女性）"]["value"], 91.2)
        self.assertEqual(measures["大腸癌（男女合計）"]["numerator"], 19074)
        self.assertEqual(measures["大腸癌（男女合計）"]["value"], 43.1)
        self.assertEqual(measures["子宮頸（女性）"]["numerator"], 1429)
        self.assertEqual(measures["子宮頸（女性）"]["value"], 7.4)
        self.assertEqual(evidence["professional_review"], "pending")
        self.assertFalse(evidence["publication_ready"])
        self.assertFalse(publication_report()["publication_ready"])


if __name__ == "__main__":
    unittest.main()
