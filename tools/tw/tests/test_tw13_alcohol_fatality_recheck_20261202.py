"""Validate the Dec. 2 Taiwan alcohol-intoxication frequency re-review."""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from review_contract import ROOT, publication_report, validate_runtime
from reader_copy_test_support import prior_review_snapshot


BASE = "988d4bff44d0663cfd01e7616738f77b7d28bb84"
ARTICLE_PATH = "locales/zh-TW/book/ch13/TW-13-046.md"
REVIEW_PATH = "localization/reviews/TW-13-046.json"
BATCH_PATH = "localization/ch13-alcohol-fatality-recheck-20261202.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
SOURCE_BUNDLE_PATH = "localization/tw-edition/sources/ch13-alcohol-fatality-recheck-20261202.json"
YEARBOOK_SOURCE_ID = "mohw_114_death_x45_20261202"
HOSPITAL_PDF_SOURCE_ID = "ch13_tpech_alcohol_overdose_pdf_20261202"
YEARBOOK_URL = "https://dep.mohw.gov.tw/Dos/fp-5069-87715-113.html"
HOSPITAL_PDF_URL = (
    "https://www-ws.gov.taipei/Download.ashx?icon=..pdf"
    "&n=MDku6YWS57K%2B5q%2BS77yM5pyD5bCO6Ie05q275Lqh5ZeOLnBkZg%3D%3D"
    "&u=LzAwMS9VcGxvYWQvNTE4L3JlbGZpbGUvMC84MTQ0My8zMTQ1N2U1Yy1jNWY2LTQ2MzgtOTk3OC04MDBlY2JhZGU0ODAucGRm"
)


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


class TaiwanAlcoholFatalityRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime(ROOT)
        cls.runtime_items = {item["id"]: item for item in cls.runtime["items"]}
        cls.runtime_sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = read_json("localization/manifest.json")
        cls.manifest_item = next(row for row in cls.manifest["entries"] if row["id"] == "TW-13-046")
        cls.review = read_json(REVIEW_PATH)
        cls.batch = read_json(BATCH_PATH)
        cls.batch_item = cls.batch["items"][0]
        cls.register = read_json(REGISTER_PATH)
        cls.source_bundle = read_json(SOURCE_BUNDLE_PATH)
        cls.history = cls.register["substantive_rechecks"]
        snapshot = prior_review_snapshot(cls(), "TW-13-046", "2027-01-02")
        cls.runtime_items["TW-13-046"] = snapshot["item"]
        cls.manifest_item = snapshot["manifest"]
        cls.review = snapshot["review"]
        cls.review_bytes = subprocess.check_output(
            ["git", "show", snapshot["record"]["prior_revision"] + ":" + REVIEW_PATH], cwd=ROOT
        )
        cls.baseline_runtime = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/runtime.json"], cwd=ROOT, text=True
        ))
        cls.baseline_item = next(row for row in cls.baseline_runtime["items"] if row["id"] == "TW-13-046")
        cls.baseline_body = subprocess.check_output(
            ["git", "show", f"{BASE}:{ARTICLE_PATH}"], cwd=ROOT
        )
        cls.baseline_review = subprocess.check_output(
            ["git", "show", f"{BASE}:{REVIEW_PATH}"], cwd=ROOT
        )
        cls.baseline_register = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:{REGISTER_PATH}"], cwd=ROOT, text=True
        ))
        cls.coverage = read_json("localization/tw-edition/coverage.json")
        cls.publication = publication_report(ROOT, cls.manifest)
        source_ids = set()
        for path in (ROOT / "localization/tw-edition/sources").glob("*.json"):
            source_ids.update(row[0] for row in json.loads(path.read_text(encoding="utf-8"))["sources"])
        cls.source_registry_ids = source_ids
        cls.baseline_coverage = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/coverage.json"], cwd=ROOT, text=True
        ))

    def test_article_hash_runtime_manifest_and_review_are_synchronized(self):
        article = self.runtime_items["TW-13-046"]["body"].encode()
        body = article.decode("utf-8")
        item = self.runtime_items["TW-13-046"]
        body_sha = digest(article)

        self.assertEqual(body, item["body"])
        self.assertEqual(body_sha, self.review["target_sha256"])
        self.assertEqual(body_sha, self.review["source_reviewed_sha256"])
        self.assertEqual(body_sha, self.batch_item["after_sha256"])
        self.assertEqual(body_sha, self.batch_item["source_reviewed_sha256"])
        self.assertEqual(item["source_ids"], self.manifest_item["sources"])
        self.assertEqual(item["source_ids"], self.batch_item["source_ids"])
        self.assertEqual(self.manifest_item["status"], "verified")
        self.assertEqual(item["review_status"], "source_checked")
        self.assertEqual((item["reviewed_at"], item["review_due_at"]), ("2026-12-02", "2027-03-02"))
        self.assertEqual((self.manifest_item["verified_at"], self.review["reviewed_at"]), ("2026-12-02", "2026-12-02"))

        body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", body))
        review_urls = {row["url"] for row in self.review["source_checks"]}
        runtime_urls = {self.runtime_sources[source_id]["url"] for source_id in item["source_ids"]}
        self.assertEqual(body_urls, review_urls)
        self.assertEqual(body_urls, runtime_urls)
        self.assertEqual(self.batch_item["review_sha256"], digest(self.review_bytes))
        self.assertEqual(self.review["source_bundle_path"], SOURCE_BUNDLE_PATH)
        self.assertEqual(self.review["source_bundle_sha256"], digest((ROOT / SOURCE_BUNDLE_PATH).read_bytes()))
        self.assertEqual(self.batch_item["source_bundle_sha256"], self.review["source_bundle_sha256"])

    def test_fatality_stat_is_limited_to_x45_death_count(self):
        body = self.runtime_items["TW-13-046"]["body"]
        source = self.runtime_sources[YEARBOOK_SOURCE_ID]
        stats = {row["kind"]: row for row in self.review["statistics_assessed"]}
        deaths = stats["administrative_death_count"]
        unavailable = stats["frequency_not_estimated"]

        self.assertLess(body.index("立即撥119"), body.index("## 台灣事件頻率與限制"))
        self.assertIn("2025年（民國114年）", body)
        self.assertIn("X45", body)
        self.assertIn("死亡45人", body)
        self.assertIn("不是急性酒精中毒就醫總數", body)
        self.assertIn("不能換算發生率或個人風險", body)
        self.assertEqual(source["url"], YEARBOOK_URL)
        self.assertEqual(source["attachment_url"], "https://www.mohw.gov.tw/dl-102168-341816db-80fa-41d5-86e7-e885b35872af.html")
        self.assertEqual((deaths["value"], deaths["unit"], deaths["numerator"], deaths["denominator"]), (45, "人", 45, None))
        self.assertEqual((deaths["period"], deaths["scope"], deaths["source_ids"]), ("2025年（民國114年）", "台灣全國", [YEARBOOK_SOURCE_ID]))
        self.assertIn("X45", deaths["event_definition"])
        self.assertIn("沒有飲酒次數或曝險人時分母", deaths["limitations"])
        self.assertIsNone(unavailable["numerator"])
        self.assertIsNone(unavailable["denominator"])
        self.assertIn("不能代表急性酒精中毒病例數", unavailable["limitations"])
        self.assertEqual(self.review["professional_review"]["obtained"], False)

    def test_taiwan_hospital_pdf_is_read_but_not_followed_when_advice_is_underspecified(self):
        body = self.runtime_items["TW-13-046"]["body"]
        source = self.runtime_sources[HOSPITAL_PDF_SOURCE_ID]
        pdf_check = next(row for row in self.review["source_checks"] if row["source_id"] == HOSPITAL_PDF_SOURCE_ID)

        self.assertEqual(source["url"], HOSPITAL_PDF_URL)
        self.assertIn("直接讀取PDF三頁", pdf_check["retrieval_method"])
        self.assertIn("119", body)
        self.assertIn("坐著、保持清醒", self.review["limits"][1])
        self.assertIn("不將這些建議用作昏迷患者指示", self.review["limits"][1])
        self.assertIn(HOSPITAL_PDF_SOURCE_ID, self.runtime_items["TW-13-046"]["source_ids"])

    def test_append_only_recheck_preserves_previous_article_review_and_register(self):
        rows = [row for row in self.history if row["id"] == "TW-13-046"]
        old_rows = [row for row in self.baseline_register["substantive_rechecks"] if row["id"] == "TW-13-046"]
        current_rows = [row for row in rows if row.get("reviewed_at") == "2026-12-02"]

        self.assertEqual(self.history[:len(self.baseline_register["substantive_rechecks"])], self.baseline_register["substantive_rechecks"])
        self.assertGreaterEqual(len(rows), len(old_rows) + 1)
        self.assertEqual(len(current_rows), 1)
        self.assertEqual(current_rows[0], self.batch_item)
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(self.batch_item["before_sha256"], digest(self.baseline_body))
        self.assertEqual(self.batch_item["previous_body"], self.baseline_body.decode("utf-8"))
        self.assertEqual(self.batch_item["prior_review_sha256"], digest(self.baseline_review))
        self.assertEqual(self.batch_item["prior_source_reviewed_sha256"], digest(self.baseline_body))
        self.assertEqual(self.batch_item["previous_source_ids"], self.baseline_item["source_ids"])
        self.assertEqual(self.batch_item["new_source_ids"], [HOSPITAL_PDF_SOURCE_ID, YEARBOOK_SOURCE_ID])
        self.assertFalse(self.batch_item["professional_review"]["obtained"])

    def test_source_bundle_and_dynamic_coverage_are_synchronized(self):
        rows = self.source_bundle["sources"]
        self.assertEqual({row[0] for row in rows}, {YEARBOOK_SOURCE_ID, HOSPITAL_PDF_SOURCE_ID})
        self.assertEqual(set(self.batch["new_source_ids"]), {row[0] for row in rows})
        for source_id, _, url, supports in rows:
            self.assertEqual(self.runtime_sources[source_id]["url"], url)
            self.assertEqual(self.runtime_sources[source_id]["supports"], supports)
        runtime_source_ids = [source["id"] for source in self.runtime["sources"]]
        self.assertEqual(len(runtime_source_ids), len(set(runtime_source_ids)))
        self.assertEqual(self.batch["counts_before"]["json_files_checked"], self.baseline_coverage["json_files_checked"])
        self.assertEqual(self.batch["counts_after"]["json_files_checked"], self.baseline_coverage["json_files_checked"] + 2)
        self.assertGreaterEqual(self.coverage["registry_sources"], len(self.source_registry_ids))
        self.assertEqual(self.batch["counts_after"]["source_registry"], self.baseline_coverage["registry_sources"] + 2)
        self.assertEqual(self.coverage["publication_completed_entries"], self.publication["publication_completed_entries"])
        self.assertEqual(self.coverage["publication_total_entries"], self.publication["publication_total_entries"])
        self.assertEqual(self.coverage["publication_ready"], self.publication["publication_ready"])
        self.assertEqual(
            self.batch["counts_after"]["publication_completed_entries"],
            self.baseline_coverage["publication_completed_entries"],
        )
        self.assertEqual(self.batch["counts_after"]["core_reviewed_entries"], self.baseline_coverage["publication_completed_entries"])
        self.assertEqual(self.batch["counts_before"]["source_registry"], self.baseline_coverage["registry_sources"])


if __name__ == "__main__":
    unittest.main()
