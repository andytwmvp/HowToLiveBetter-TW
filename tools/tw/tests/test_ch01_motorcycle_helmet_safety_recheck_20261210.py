"""Validate the December 10 motorcycle helmet evidence and append-only review."""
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
from review_contract import ROOT, validate_runtime


BASE = "a68e8902f6cf10b6302b57371e602c76b274c10a"
ITEM_ID = "TW-01-002"
REVIEWED_AT = "2026-12-10"
REVIEW_DUE_AT = "2027-03-10"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
REVIEW_PATH = f"localization/reviews/{ITEM_ID}.json"
BUNDLE_PATH = "localization/tw-edition/sources/ch01-motorcycle-helmet-safety-recheck-20261210.json"
NEW_SOURCE_IDS = {
    "ch01_motc_moto_rider_deaths_2026sep",
    "ch01_168_motc_preliminary_stats_note",
    "ch01_motc_30day_death_method_2026",
    "ch01_taipei_road_rule_art88_amendment_20260626",
    "ch01_east_helmet_meta_2025",
    "ch01_taiwan_moto_helmet_case_control_2011",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Chapter01MotorcycleHelmetSafetyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime(ROOT)
        cls.item = next(row for row in cls.runtime["items"] if row["id"] == ITEM_ID)
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.manifest_entry = next(
            row for row in read_json("localization/manifest.json")["entries"]
            if row["id"] == ITEM_ID
        )
        cls.review = read_json(REVIEW_PATH)
        cls.bundle = read_json(BUNDLE_PATH)
        cls.register = read_json(REGISTER_PATH)
        cls.history = cls.register["substantive_rechecks"]
        cls.records = [
            row for row in cls.history
            if row["id"] == ITEM_ID and row.get("reviewed_at") == REVIEWED_AT
        ]
        cls.record = cls.records[0] if len(cls.records) == 1 else {}
        cls.baseline_runtime = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/runtime.json"],
            cwd=ROOT, text=True,
        ))
        cls.baseline_review = subprocess.check_output(
            ["git", "show", f"{BASE}:{REVIEW_PATH}"], cwd=ROOT
        )
        cls.baseline_register = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:{REGISTER_PATH}"], cwd=ROOT, text=True
        ))

    def test_body_sources_review_and_append_only_history_are_synchronized(self):
        raw = (ROOT / self.manifest_entry["target_path"]).read_bytes()
        body_sha = digest(raw)
        self.assertEqual(raw.decode("utf-8"), self.item["body"])
        self.assertEqual(body_sha, self.review["target_sha256"])
        self.assertEqual(body_sha, self.review["source_reviewed_sha256"])
        self.assertEqual(body_sha, self.record["after_sha256"])
        self.assertEqual(self.review["before_sha256"], self.record["before_sha256"])
        self.assertEqual(git_history.rewritten_revision(self.record["prior_revision"]), BASE)
        self.assertEqual(self.record["prior_review_sha256"], digest(self.baseline_review))
        self.assertEqual(self.manifest_entry["sources"], self.item["source_ids"])
        self.assertEqual(self.item["source_ids"], self.review["source_ids"])
        self.assertEqual(self.item["source_ids"], self.record["source_ids"])
        self.assertEqual(self.review["source_checks"], self.record["source_checks"])
        self.assertEqual(self.review["limits"], self.record["limits"])
        self.assertEqual(self.item["reviewed_at"], REVIEWED_AT)
        self.assertEqual(self.review["reviewed_at"], REVIEWED_AT)
        self.assertEqual(self.manifest_entry["verified_at"], REVIEWED_AT)
        self.assertEqual(self.item["review_due_at"], REVIEW_DUE_AT)
        self.assertEqual(self.review["review_due_at"], REVIEW_DUE_AT)
        self.assertEqual(self.record["review_due_at"], REVIEW_DUE_AT)
        self.assertEqual(self.record["review_sha256"], digest((ROOT / REVIEW_PATH).read_bytes()))
        self.assertEqual(self.review["source_bundle_path"], BUNDLE_PATH)
        self.assertEqual(self.review["source_bundle_sha256"], digest((ROOT / BUNDLE_PATH).read_bytes()))
        self.assertEqual(self.record["source_bundle_sha256"], self.review["source_bundle_sha256"])
        self.assertEqual(git_history.rewritten_revision(self.bundle["baseline_main_sha"]), BASE)
        self.assertEqual(self.bundle["checked_at"], REVIEWED_AT)

        old_rows = self.baseline_register["substantive_rechecks"]
        self.assertEqual(self.history[:len(old_rows)], old_rows)
        new_rows = self.history[len(old_rows):]
        new_records = [
            row for row in new_rows
            if row["id"] == ITEM_ID and row.get("reviewed_at") == REVIEWED_AT
        ]
        self.assertEqual(self.records, [self.record])
        self.assertEqual(new_records, [self.record])
        old_item = next(row for row in self.baseline_runtime["items"] if row["id"] == ITEM_ID)
        self.assertEqual(
            self.record["before_sha256"], digest(old_item["body"].encode("utf-8"))
        )
        self.assertEqual(
            self.record["prior_source_reviewed_sha256"],
            json.loads(self.baseline_review)["source_reviewed_sha256"],
        )
        audit.validate_recheck_history(ROOT, self.record, self.item)

    def test_current_source_ids_and_retired_snapshot_are_preserved(self):
        self.assertEqual(set(self.review["new_source_ids"]), NEW_SOURCE_IDS)
        self.assertEqual({row[0] for row in self.bundle["sources"]}, NEW_SOURCE_IDS)
        self.assertTrue(NEW_SOURCE_IDS.issubset(self.sources))
        self.assertEqual(
            {check["url"] for check in self.review["source_checks"]},
            {self.sources[source_id]["url"] for source_id in self.item["source_ids"]},
        )
        old_sources = {row["id"]: row for row in self.baseline_runtime["sources"]}
        retired_id = "ch01_motc_moto_rider_deaths_2026aug"
        self.assertEqual(self.sources[retired_id], old_sources[retired_id])
        retirement = next(row for row in self.record["retired_sources"] if row["id"] == retired_id)
        self.assertEqual(
            retirement["prior_source_sha256"],
            digest(json.dumps(old_sources[retired_id], ensure_ascii=False, sort_keys=True).encode("utf-8")),
        )
        self.assertEqual(retirement["replacement_ids"], ["ch01_motc_moto_rider_deaths_2026sep"])

        body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", self.item["body"]))
        self.assertEqual(body_urls, {check["url"] for check in self.review["source_checks"]})

    def test_taiwan_rules_safety_actions_and_frequency_limits_are_explicit(self):
        body = self.item["body"]
        self.assertLess(body.index("立即撥119求援或就醫"), body.index("## 事故規模與研究證據"))
        for claim in (
            "1,208人",
            "初步數字",
            "近一年資料可能因資料修正而變動",
            "自然死亡或其他非交通因素死亡",
            "沒有騎乘人數、里程或旅次等暴露分母",
            "方向盤式轉向系統",
            "2026年6月26日發布、同月30日施行",
            "OR 0.48，95% CI 0.41–0.56",
            "435名因頭部受傷至急診的騎士及23名事故現場死亡者",
            "OR 4.54，95% CI 1.25–16.5",
            "OR 1.94，95% CI 1.33–2.82",
            "1頂有品質項目不符合",
            "不是衝擊吸收試驗不合格",
        ):
            self.assertIn(claim, body)
        self.assertNotIn("1,055人", body)
        self.assertTrue(self.review["professional_review"]["required"])
        self.assertFalse(self.review["professional_review"]["obtained"])
        self.assertEqual(self.record["status"], "ai_source_rechecked_professional_pending")

        stats = self.review["statistics_assessed"]
        traffic = next(row for row in stats if row["topic"] == "全國機車騎士交通事故後30日死亡行政統計")
        self.assertEqual((traffic["value"], traffic["numerator"], traffic["denominator"]), (1208, 1208, None))
        self.assertEqual(traffic["period"], "2026-01-01至2026-09-30")
        self.assertEqual(traffic["geographic_scope"], "臺灣全國")
        self.assertIn("ch01_168_motc_preliminary_stats_note", traffic["source_ids"])
        east = next(row for row in stats if row["topic"] == "安全帽使用與成人機車騎士死亡勝算之統合估計")
        self.assertEqual(east["value"]["studies"], 28)
        self.assertEqual(east["value"]["mortality_odds_ratio"], 0.48)
        self.assertIn("摘要未提供合併樣本總數", east["denominator"])
        taiwan = next(row for row in stats if row["topic"] == "臺灣單一醫學中心機車安全帽病例對照研究")
        self.assertEqual((taiwan["value"]["cases"], taiwan["value"]["controls"]), (458, 458))
        self.assertIn("非全臺代表樣本", taiwan["limitations"])


if __name__ == "__main__":
    unittest.main()
