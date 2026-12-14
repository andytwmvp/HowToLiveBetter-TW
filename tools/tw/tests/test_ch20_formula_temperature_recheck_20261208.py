"""Hash-bound review of infant formula preparation and temperature guidance."""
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

import retroactive_audit as audit
from review_contract import validate_runtime
from ci_language_policy import audit_drafts

BASE = "65a8ea971cb94143369932c963b27d244f9d738b"
DATE = "2026-12-09"
BUNDLE_DATE = "2026-12-08"
DUE = "2027-03-09"
ITEM_ID = "TW-20-005"
ARTICLE = "locales/zh-TW/book/ch20/TW-20-005.md"
REVIEW = "localization/reviews/TW-20-005.json"
BATCH = "localization/ch20-formula-temperature-recheck-20261208.json"
BUNDLE = "localization/tw-edition/sources/ch20-formula-temperature-recheck-20261208.json"
REGISTER = "localization/retroactive-review-register-20261019.json"
NEW_SOURCE_IDS = {
    "tw20_hpa_probiotic_formula_temperature_2023",
    "tw20_fda_cronobacter_highrisk_2024",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class FormulaTemperatureRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.item = cls.items[ITEM_ID]
        cls.manifest = read_json("localization/manifest.json")
        cls.manifest_item = next(row for row in cls.manifest["entries"] if row["id"] == ITEM_ID)
        cls.review = read_json(REVIEW)
        cls.batch = read_json(BATCH)
        cls.batch_item = cls.batch["items"][0]
        cls.bundle = read_json(BUNDLE)
        cls.register = read_json(REGISTER)
        cls.history = cls.register["substantive_rechecks"]
        cls.record = next(
            row for row in cls.history
            if row["id"] == ITEM_ID and row.get("reviewed_at") == DATE
        )
        cls.base_runtime = json.loads(git_bytes(BASE, "localization/tw-edition/runtime.json"))
        cls.base_item = next(row for row in cls.base_runtime["items"] if row["id"] == ITEM_ID)
        cls.base_register = json.loads(git_bytes(BASE, REGISTER))
        cls.base_review = git_bytes(BASE, REVIEW)
        cls.article = (ROOT / ARTICLE).read_text(encoding="utf-8")
        cls.coverage = read_json("localization/tw-edition/coverage.json")

    def test_hashes_sources_and_append_only_history_match(self):
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual((self.batch["reviewed_at"], self.batch["review_due_at"]), (DATE, DUE))
        self.assertEqual(self.item["body"], self.article)
        body_sha = digest(self.article.encode("utf-8"))
        self.assertEqual(body_sha, self.review["target_sha256"])
        self.assertEqual(body_sha, self.review["source_reviewed_sha256"])
        self.assertEqual(body_sha, self.record["after_sha256"])
        self.assertEqual(body_sha, self.batch_item["after_sha256"])
        self.assertEqual(self.record["before_sha256"], digest(self.base_item["body"].encode("utf-8")))
        self.assertEqual(self.record["before_sha256"], self.batch_item["before_sha256"])
        self.assertEqual(self.record["previous_body"], self.base_item["body"])
        self.assertEqual(self.record["prior_review_sha256"], digest(self.base_review))
        self.assertEqual(self.review["prior_review_sha256"], digest(self.base_review))
        self.assertEqual(self.record["source_ids"], self.item["source_ids"])
        self.assertEqual(self.item["source_ids"], self.manifest_item["sources"])
        self.assertEqual(self.review["source_ids"], self.item["source_ids"])
        self.assertEqual(self.item["reviewed_at"], DATE)
        self.assertEqual(self.item["review_due_at"], DUE)
        self.assertEqual(self.manifest_item["status"], "verified")
        self.assertEqual(set(self.batch["new_source_ids"]), NEW_SOURCE_IDS)

        prior_rows = self.base_register["substantive_rechecks"]
        self.assertEqual(self.history[:len(prior_rows)], prior_rows)
        appended = self.history[len(prior_rows):]
        self.assertTrue(appended)
        self.assertEqual(appended[0], self.record)
        self.assertEqual(
            sum(row == self.record for row in appended), 1,
            "later valid append-only reviews may follow this batch, but this record must occur once",
        )
        audit.validate_recheck_history(ROOT, self.record, self.item)

        body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", self.article))
        source_urls = {self.sources[key]["url"] for key in self.item["source_ids"]}
        review_urls = {row["url"] for row in self.review["source_checks"]}
        self.assertEqual(body_urls, source_urls)
        self.assertEqual(body_urls, review_urls)

    def test_temperature_conflict_is_specific_and_actionable(self):
        for phrase in (
            "未滿2個月、早產、低出生體重或免疫功能較弱",
            "不低於70°C",
            "若一時沒有70°C以上的熱水",
            "新鮮、乾淨的室溫水沖調，立即餵食，不要留作保存",
            "單一醫療院所針對暫時沒有熱水的指引",
            "不是所有配方和寶寶都適用的統一方式",
            "國民健康署2023年的益生菌文章",
            "約40°C",
            "該文章沒有列出產品或品牌",
            "不能只因配方含益生菌",
            "若快到下一餐",
            "不要靠網路資訊猜測",
            "不要自行選一個水溫、改變濃度或替換醫療特殊配方",
            "美國每年約2至4起",
            "不是台灣發生率",
        ):
            self.assertIn(phrase, self.article)
        self.assertNotIn("本次審查", self.article)
        self.assertNotIn("AI輔助", self.article)
        self.assertTrue(self.review["professional_review"]["required"])
        self.assertFalse(self.review["professional_review"]["obtained"])
        self.assertTrue(any(row["kind"] == "frequency_not_estimated"
                            for row in self.review["statistics_assessed"]))
        us_stat = next(row for row in self.review["statistics_assessed"]
                       if row["kind"] == "foreign_statistic_excluded")
        self.assertIsNone(us_stat["denominator"])
        self.assertIn("美國", us_stat["geographic_scope"])
        self.assertIn("不拿來推估台灣風險", us_stat["limitations"])

    def test_new_source_bundle_and_live_counts_are_synchronized(self):
        self.assertEqual(self.batch["source_bundle_path"], BUNDLE)
        self.assertEqual(self.batch["source_bundle_sha256"], digest((ROOT / BUNDLE).read_bytes()))
        self.assertEqual(self.review["source_bundle_sha256"], self.batch["source_bundle_sha256"])
        self.assertEqual(git_history.rewritten_revision(self.bundle["baseline_main_sha"]), BASE)
        self.assertEqual(self.bundle["checked_at"], BUNDLE_DATE)
        self.assertEqual({row[0] for row in self.bundle["sources"]}, NEW_SOURCE_IDS)
        for source_id, title, url, supports in self.bundle["sources"]:
            source = self.sources[source_id]
            self.assertEqual((source["title"], source["url"], source["supports"]),
                             (title, url, supports))
        self.assertEqual(self.coverage, audit_drafts())
        baseline_coverage = json.loads(git_bytes(BASE, "localization/tw-edition/coverage.json"))
        self.assertEqual(self.batch["counts_before"]["core_reviewed_entries"],
                         baseline_coverage["publication_completed_entries"])
        self.assertGreaterEqual(self.coverage["publication_completed_entries"],
                                self.batch["counts_after"]["core_reviewed_entries"])
        self.assertGreaterEqual(self.coverage["publication_completed_entries"],
                                self.batch["counts_after"]["core_reviewed_entries"])
        self.assertGreaterEqual(len(self.runtime["items"]),
                                self.batch["counts_after"]["runtime_items"])
        self.assertGreaterEqual(len(self.runtime["sources"]),
                                self.batch["counts_after"]["runtime_sources"])
        self.assertGreaterEqual(self.coverage["registry_sources"],
                                self.batch["counts_after"]["source_registry"])
        self.assertGreaterEqual(self.coverage["json_files_checked"],
                                self.batch["counts_after"]["json_files_checked"])
        self.assertGreaterEqual(len(self.history),
                                self.batch["counts_after"]["substantive_rechecks"])


if __name__ == "__main__":
    unittest.main()
