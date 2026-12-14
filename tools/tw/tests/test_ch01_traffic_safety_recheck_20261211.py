"""第1章道路交通安全統計更新及歷史回溯再審契約。"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from retroactive_audit import validate_recheck_history
from review_contract import ROOT, validate_entry, validate_runtime


BASE = "ede226071ef64a769ec7b44a6268f8fe846a9d5e"
ITEM_ID = "TW-01-009"
REVIEW_PATH = "localization/reviews/TW-01-009.json"
BUNDLE_PATH = "localization/tw-edition/sources/ch01-road-safety-recheck-20261211.json"
NEW_SOURCE_IDS = {
    "ch01_roadsafety_dui_deaths_2026jansep",
    "ch01_freeway_distraction_fatigue_a1_2026janoct",
    "ch01_motc_medication_driving_20250819",
    "ch01_freeway_driving_three_nos_20260515",
    "ch01_motc168_sober_return_options_2022",
    "ch01_nfa_ambulance_use_guide_2018",
    "ch01_npa_traffic_accident_handbook",
    "ch01_road_accident_handling_rules_art3_2024",
}


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Chapter01TrafficSafetyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = load_json("localization/manifest.json")
        cls.runtime = validate_runtime()
        cls.register = load_json("localization/retroactive-review-register-20261019.json")
        cls.review = load_json(REVIEW_PATH)
        cls.bundle = load_json(BUNDLE_PATH)
        cls.entry = next(row for row in cls.manifest["entries"] if row["id"] == ITEM_ID)
        cls.item = next(row for row in cls.runtime["items"] if row["id"] == ITEM_ID)
        cls.record = next(
            row for row in reversed(cls.register["substantive_rechecks"])
            if row["id"] == ITEM_ID and row.get("after_sha256") == cls.review["target_sha256"]
        )
        cls.body = (ROOT / cls.entry["target_path"]).read_bytes()
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.base_runtime = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/runtime.json"],
            cwd=ROOT,
            text=True,
        ))
        cls.base_review = subprocess.check_output(
            ["git", "show", f"{BASE}:{REVIEW_PATH}"], cwd=ROOT
        )

    def test_body_manifest_runtime_review_and_append_only_history_match(self):
        body_sha = digest(self.body)
        self.assertTrue(validate_entry(self.entry))
        self.assertEqual(self.body.decode("utf-8"), self.item["body"])
        self.assertEqual(self.entry["sources"], self.item["source_ids"])
        self.assertEqual(self.review["source_ids"], self.item["source_ids"])
        self.assertEqual(self.record["source_ids"], self.item["source_ids"])
        self.assertEqual(self.review["reviewed_at"], "2026-12-12")
        self.assertEqual(self.review["review_due_at"], "2027-03-12")
        self.assertEqual(self.entry["verified_at"], self.review["reviewed_at"])
        self.assertEqual(self.review["target_sha256"], body_sha)
        self.assertEqual(self.review["source_reviewed_sha256"], body_sha)
        self.assertEqual(self.record["before_sha256"], self.review["before_sha256"])
        self.assertEqual(self.record["after_sha256"], body_sha)
        self.assertEqual(git_history.rewritten_revision(self.record["prior_revision"]), BASE)
        self.assertEqual(self.record["prior_review_sha256"], digest(self.base_review))
        self.assertEqual(self.record["review_sha256"], digest((ROOT / REVIEW_PATH).read_bytes()))
        self.assertEqual(self.review["source_bundle_sha256"], digest((ROOT / BUNDLE_PATH).read_bytes()))
        self.assertEqual(self.record["source_bundle_sha256"], self.review["source_bundle_sha256"])
        self.assertEqual(self.record["source_checks"], self.review["source_checks"])
        self.assertEqual(self.record["limits"], self.review["limits"])
        self.assertTrue(NEW_SOURCE_IDS.issubset(self.sources))
        self.assertEqual(
            {check["url"] for check in self.review["source_checks"]},
            {self.sources[source_id]["url"] for source_id in self.item["source_ids"]},
        )
        validate_recheck_history(ROOT, self.record, self.item)

    def test_statistics_keep_periods_event_definitions_and_denominators_separate(self):
        stats = {row["topic"]: row for row in self.record["statistics_assessed"]}
        alcohol = stats["交通部168酒駕事故死傷與執法件數"]
        dashboard = stats["道安總動員快覽酒駕案件死亡人數"]
        freeway = stats["國道A1分心疲勞死亡事故"]

        self.assertEqual(alcohol["period"], "2025全年；2026-01至2026-08")
        self.assertEqual(alcohol["numerator"]["2025全年"]["30日死亡人數"], 143)
        self.assertEqual(alcohol["numerator"]["2026年1至8月"]["30日死亡人數"], 76)
        self.assertIn("0.15 mg/L", alcohol["event_definition"])
        self.assertIn("暴露分母", alcohol["denominator"])

        self.assertEqual(dashboard["period"], "2026-01至2026-09；官方標示為初估")
        self.assertEqual(dashboard["numerator"]["酒駕案件導致死亡人數"], 89)
        self.assertIn("未見與交通部168相同", dashboard["event_definition"])
        self.assertIn("暴露分母", dashboard["denominator"])
        self.assertIn("未提供全體駕駛人數", dashboard["denominator"])

        self.assertEqual(freeway["period"], "2026-01至2026-10；官方新聞稿發布於2026-11-18")
        self.assertEqual(freeway["numerator"], {"A1死亡事故件數": 25, "死亡人數": 26})
        self.assertIn("分心疲勞", freeway["event_definition"])
        self.assertIn("沒有車流", freeway["limitations"])

        body = self.item["body"]
        self.assertLess(
            body.index("## 適用情境與先做什麼"),
            body.index("## 臺灣交通統計及限制"),
        )
        self.assertIn("89人", body)
        self.assertIn("25件、26人死亡", body)
        self.assertIn("分心與疲勞分別列出", body)
        self.assertNotIn("14名死者", body)
        self.assertNotIn("約占整體事故五成", body)
        self.assertIn("不能換算個人機率", body)

    def test_reader_actions_have_direct_taiwan_sources(self):
        body = self.item["body"]
        self.assertIn("嗜睡或疲勞、頭暈或視線模糊", body)
        self.assertIn("交通部公路局：常見用藥安全駕駛指引", body)
        self.assertIn("酒後不開車與安全返家選項", body)
        self.assertIn("高速公路局：國道行駛「三不」原則", body)
        self.assertIn("機車拒絕分心與疲勞駕駛", body)
        self.assertIn("消防救護車使用指南", body)
        self.assertIn("用路人安全手冊—交通事故處理原則", body)
        self.assertIn("道路交通事故處理辦法第3條", body)
        self.assertIn("有人受傷時儘速救護並通知消防機關（119）", body)
        self.assertIn("有人傷亡或需要警方處理時通知警察（110）", body)
        self.assertIn("不要為放置警告標誌而冒險進入車道", body)
        checks = {row["source_id"] for row in self.review["source_checks"]}
        self.assertTrue(NEW_SOURCE_IDS.issubset(checks))
        self.assertNotIn("ch01_tpe_traffic_faq_202609", checks)
        self.assertIn("tw02_motc_fatigue_driving_2025", checks)

    def test_new_source_bundle_is_additive_and_old_review_remains_recorded(self):
        old_sources = {row["id"]: row for row in self.base_runtime["sources"]}
        for source_id, source in old_sources.items():
            self.assertEqual(self.sources[source_id], source)
        bundle_rows = self.bundle["sources"]
        self.assertEqual({row[0] for row in bundle_rows}, NEW_SOURCE_IDS)
        for row in bundle_rows:
            self.assertEqual(
                row,
                [self.sources[row[0]][key] for key in ("id", "title", "url", "supports")],
            )

        batch_source_ids = [row[0] for row in bundle_rows]
        batch_source_id_set = set(batch_source_ids)
        appended = [
            source["id"]
            for source in self.runtime["sources"][len(self.base_runtime["sources"]):]
            if source["id"] in batch_source_id_set
        ]
        self.assertEqual(
            appended,
            batch_source_ids,
        )

        self.assertNotIn("ch01_tpe_traffic_faq_202609", self.item["source_ids"])
        self.assertIn("ch01_tpe_traffic_faq_202609", self.sources)

        old_review_row = next(
            row for row in self.register["substantive_rechecks"]
            if row["id"] == ITEM_ID and row.get("reviewed_at") == "2026-11-08"
        )
        self.assertEqual(old_review_row["after_sha256"], "294ed87f0257a7a0c33c5d1adc0a0673290fcf0cebd871ccbf091c3e3d97d4c3")
        self.assertEqual(
            old_review_row["statistics_assessed"][1]["numerator"],
            "27件死亡事故、30名死者、14名分心駕駛歸因死者",
        )


if __name__ == "__main__":
    unittest.main()
