"""TW-13-015 台灣急救頻率與腎上腺素自動注射器取得再審契約。"""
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
from reader_copy_test_support import snapshot_before_later_review
import retroactive_audit as audit
from review_contract import validate_runtime


BASE = "2b5d5252dde200aaf8d047c031987610a598f8db"
ITEM_ID = "TW-13-015"
DATE = "2026-12-14"
DUE = "2027-03-14"
REGISTER = "localization/retroactive-review-register-20261019.json"
STAGE = "localization/ch13-anaphylaxis-access-recheck-20261214.json"
BUNDLE = "localization/tw-edition/sources/ch13-anaphylaxis-access-recheck-20261214.json"
NEW_SOURCE_IDS = {
    "ch13_ana_tfda_permits_20261214",
    "ch13_ana_tfda_supply_20261214",
    "ch13_ana_nhi_items_20261214",
    "ch13_ana_pharmacy_enforcement_rule_20261214",
    "ch13_ana_ntuh_ed_abstract_2012_2022",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_json(revision, path):
    raw = subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)
    return json.loads(raw)


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


class AnaphylaxisAccessRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.item = next(row for row in cls.runtime["items"] if row["id"] == ITEM_ID)
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.manifest = next(
            row for row in read_json("localization/manifest.json")["entries"]
            if row["id"] == ITEM_ID
        )
        cls.review = read_json(f"localization/reviews/{ITEM_ID}.json")
        cls.register = read_json(REGISTER)
        cls.batch = read_json(STAGE)
        cls.bundle = read_json(BUNDLE)
        cls.record = next(
            row for row in reversed(cls.register["substantive_rechecks"])
            if row["id"] == ITEM_ID and row.get("reviewed_at") == DATE
        )

    def setUp(self):
        snapshot = snapshot_before_later_review(self, ITEM_ID, DATE)
        self.item = snapshot["item"]
        self.review = snapshot["review"]
        self.manifest = snapshot["manifest"]

    def test_body_runtime_manifest_review_and_append_only_history_match(self):
        raw = self.item["body"].encode("utf-8")
        body = raw.decode("utf-8")
        body_sha = sha256(raw)

        self.assertEqual(self.item["body"], body)
        self.assertEqual(body_sha, self.review["target_sha256"])
        self.assertEqual(body_sha, self.review["after_sha256"])
        self.assertEqual(body_sha, self.record["after_sha256"])
        self.assertEqual(self.manifest["sources"], self.item["source_ids"])
        self.assertEqual(self.review["source_ids"], self.item["source_ids"])
        self.assertEqual(self.record["source_ids"], self.item["source_ids"])
        self.assertEqual(self.review["source_checks"], self.record["source_checks"])
        self.assertEqual(self.review["limits"], self.record["limits"])
        reader_limits = []
        for limit in self.review["limits"]:
            normalized, _ = audit.normalize_reader_item_v5({"id": ITEM_ID, "limits": limit})
            if normalized["limits"]:
                reader_limits.append(normalized["limits"])
        self.assertEqual(self.item["limits"], " ".join(reader_limits))
        self.assertNotIn("AI輔助", self.item["limits"])
        self.assertNotIn("專業審閱", self.item["limits"])
        self.assertEqual(self.item["reviewed_at"], DATE)
        self.assertEqual(self.review["reviewed_at"], DATE)
        self.assertEqual(self.item["review_due_at"], DUE)
        self.assertEqual(self.review["review_due_at"], DUE)
        self.assertEqual(self.record["review_due_at"], DUE)
        self.assertEqual(self.record["review_sha256"],
                         snapshot_before_later_review(self, ITEM_ID, DATE)["record"]["review_sha256"])
        self.assertEqual(self.record["status"], "ai_source_rechecked_professional_pending")
        self.assertTrue(self.record["professional_review"]["required"])
        self.assertFalse(self.record["professional_review"]["obtained"])

        baseline_runtime = git_json(BASE, "localization/tw-edition/runtime.json")
        baseline_item = next(row for row in baseline_runtime["items"] if row["id"] == ITEM_ID)
        self.assertEqual(self.record["before_sha256"], sha256(baseline_item["body"].encode("utf-8")))
        baseline_review = subprocess.check_output(
            ["git", "show", f"{BASE}:localization/reviews/{ITEM_ID}.json"], cwd=ROOT
        )
        self.assertEqual(git_history.rewritten_revision(self.record["prior_revision"]), BASE)
        self.assertEqual(self.record["prior_review_sha256"], sha256(baseline_review))
        baseline_register = git_json(BASE, REGISTER)
        old_rows = baseline_register["substantive_rechecks"]
        current_rows = self.register["substantive_rechecks"]
        self.assertEqual(current_rows[:len(old_rows)], old_rows)
        self.assertEqual(current_rows[len(old_rows):len(old_rows) + 1], [self.record])
        self.assertEqual(self.batch["items"], [self.record])
        self.assertEqual(snapshot_before_later_review(self, ITEM_ID, DATE)["record"], self.record)

    def test_taiwan_frequency_estimates_keep_distinct_scopes_and_limits(self):
        body = self.item["body"]
        emergency_end = body.index("## 平時準備與費用")
        statistics_start = body.index("## 台灣資料與限制")
        self.assertLess(body.index("撥119"), statistics_start)
        self.assertLess(emergency_end, statistics_start)
        self.assertIn("2,496名首次診斷患者及34,430,000人年", body)
        self.assertIn("每10萬人年7.25例", body)
        self.assertIn("單一醫學中心急診病歷摘要", body)
        self.assertIn("158名", body)
        self.assertIn("2012年的每10萬人9.2例上升至2022年的16.7例", body)
        self.assertIn("沒有交代計算時使用的分母與涵蓋人口", body)
        self.assertIn("不能當作全台發生率", body)

        stats = self.record["statistics_assessed"]
        national = next(row for row in stats if row["source_ids"] == ["ch13_ana_incidence_nhi_2001_2013_20261124"])
        self.assertEqual(national["period"], "2001年至2013年；研究於2018年發表")
        self.assertEqual(national["numerator"], 2496)
        self.assertEqual(national["denominator"], 34430000)
        self.assertIn("人年", national["unit"])
        self.assertIn("不能推算", national["limitations"])

        single_center = next(row for row in stats if row.get("source_id") == "ch13_ana_ntuh_ed_abstract_2012_2022")
        self.assertEqual(single_center["period"], "2012至2022年；收錄於醫學會第二五八屆學術演講會摘要集")
        self.assertEqual(single_center["denominator"], "摘要未提供每年人口數、急診就診總量、服務區域或其他計算分母。")
        self.assertIn("單一醫學中心", single_center["geographic_scope"])
        self.assertIn("無法核算或外推為全台發生率", single_center["limitations"])

    def test_access_guidance_and_sources_are_supported_and_not_overstated(self):
        body = self.item["body"]
        for phrase in (
            "0.15毫克", "0.3毫克", "限由醫師使用", "醫師處方藥",
            "不代表目前每家醫院或藥局都有現貨", "2026年11月28日",
            "不能因此說腎上腺素一律沒有健保給付", "不要因等待處方、購買或取得裝置而延誤撥119",
        ):
            self.assertIn(phrase, body)
        self.assertNotIn("腎上腺素一律沒有健保給付", body.replace("不能因此說腎上腺素一律沒有健保給付", ""))

        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(self.batch["reviewed_at"], DATE)
        self.assertEqual(self.batch["review_due_at"], DUE)
        self.assertEqual(set(self.batch["new_source_ids"]), NEW_SOURCE_IDS)
        self.assertEqual(self.batch["article_ids"], [ITEM_ID])
        self.assertEqual(self.review["source_bundle_path"], BUNDLE)
        self.assertEqual(self.review["source_bundle_sha256"], sha256((ROOT / BUNDLE).read_bytes()))
        self.assertEqual(git_history.rewritten_revision(self.bundle["baseline_main_sha"]), BASE)
        bundle_ids = {row[0] for row in self.bundle["sources"]}
        self.assertEqual(bundle_ids, NEW_SOURCE_IDS)
        self.assertTrue(NEW_SOURCE_IDS.issubset(set(self.item["source_ids"])))
        self.assertEqual(
            {source_id: self.sources[source_id]["url"] for source_id in self.item["source_ids"]},
            {check["source_id"]: check["url"] for check in self.review["source_checks"]},
        )
        body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", body))
        self.assertEqual(body_urls, {self.sources[source_id]["url"] for source_id in self.item["source_ids"]})
        self.assertNotRegex(body, r"(批次摘要|AI協助|本次.{0,12}(?:審查|再審|核對)|CI\s*(?:成功|通過)|PR\s*#\d+|待專業審閱|fork管理|本輪|本批)")
        self.assertFalse(self.record["professional_review"]["obtained"])

        coverage = read_json("localization/tw-edition/coverage.json")
        self.assertFalse(coverage["publication_ready"])
        self.assertGreaterEqual(coverage["core_reviewed_entries"], self.batch["counts_after"]["core_completed"])


if __name__ == "__main__":
    unittest.main()
