"""Protect the 2026-12-10 Taiwan older-adult fall-statistics recheck."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from retroactive_audit import validate_recheck_history
from review_contract import ROOT, validate_entry, validate_runtime

BASE = "788adb8d0f91139fd3fc78126af868d7900ef072"
ITEM_ID = "TW-01-013"
NEW_SOURCE_IDS = {
    "ch01_mohw_fall_icope_six_months_2025",
    "ch01_mohw_falls_by_age_114_2026",
    "ch01_vghtpe_head_injury_2026",
    "ch01_miaoli_fire_ems_head_injury_2026",
    "ch01_nhi_er_triage_2023",
    "ch01_nfa_ambulance_guide_2018",
    "ch01_hpa_nhis_110_falls_report_2024",
    "ch01_hpa_nhis_110_falls_questionnaire_2024",
    "ch01_nice_head_injury_ng232_2023",
    "ch01_tsem_anticoagulant_headinjury_2025",
}
REGISTER = "localization/retroactive-review-register-20261019.json"
REVIEW = "localization/reviews/TW-01-013.json"
BUNDLE = "localization/tw-edition/sources/ch01-fall-frequency-recheck-20261210.json"


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Chapter01FallFrequencyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = load_json("localization/manifest.json")
        cls.runtime = validate_runtime()
        cls.register = load_json(REGISTER)
        cls.review = load_json(REVIEW)
        cls.bundle = load_json(BUNDLE)
        cls.entry = next(row for row in cls.manifest["entries"] if row["id"] == ITEM_ID)
        cls.item = next(row for row in cls.runtime["items"] if row["id"] == ITEM_ID)
        cls.record = next(
            row for row in cls.register["substantive_rechecks"]
            if row["id"] == ITEM_ID
            and row.get("reviewed_at") == "2026-12-11"
            and row.get("after_sha256") == cls.review["target_sha256"]
        )
        cls.body = (ROOT / cls.entry["target_path"]).read_bytes()
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}

    def test_body_runtime_manifest_review_and_bundle_are_synchronized(self):
        self.assertTrue(validate_entry(self.entry))
        self.assertEqual(self.body.decode("utf-8"), self.item["body"])
        self.assertEqual(self.entry["sources"], self.item["source_ids"])
        self.assertEqual(self.review["source_ids"], self.item["source_ids"])
        self.assertEqual(self.record["source_ids"], self.item["source_ids"])
        self.assertEqual(self.review["reviewed_at"], "2026-12-11")
        self.assertEqual(self.review["review_due_at"], "2027-03-11")
        self.assertEqual(self.review["target_sha256"], digest(self.body))
        self.assertEqual(self.review["source_reviewed_sha256"], digest(self.body))
        self.assertEqual(self.record["after_sha256"], digest(self.body))
        self.assertEqual(self.record["review_sha256"], digest((ROOT / REVIEW).read_bytes()))
        self.assertEqual(
            self.review["source_bundle_sha256"], digest((ROOT / BUNDLE).read_bytes())
        )
        self.assertTrue(NEW_SOURCE_IDS.issubset(self.sources))
        self.assertEqual(
            {check["url"] for check in self.review["source_checks"]},
            {self.sources[source_id]["url"] for source_id in self.item["source_ids"]},
        )

    def test_latest_statistics_keep_age_groups_and_denominators_distinct(self):
        stats = self.record["statistics_assessed"]
        fall_deaths = next(stat for stat in stats if stat["period"] == "2025年（民國114年）")
        self.assertEqual(
            fall_deaths["numerator"],
            {"65至74歲死亡人數": 406, "75至84歲死亡人數": 391, "85歲以上死亡人數": 306},
        )
        self.assertEqual(
            [fall_deaths["value"][age]["crude_death_rate_per_100000"] for age in (
                "65至74歲", "75至84歲", "85歲以上"
            )],
            [14.003628871412699, 31.835944735731101, 67.473556319471896],
        )
        self.assertIsNone(fall_deaths["denominator"])
        self.assertIn("對應年齡層人口", fall_deaths["denominator_definition"])
        self.assertIn("不是跌倒事件數", self.item["body"])
        self.assertIn("不能解讀為個人每年跌倒的機率", self.item["body"])
        self.assertNotIn("2023年65歲以上跌倒死亡率為每10萬名同齡人口26.4", self.item["body"])

        artifact = self.bundle["retrieved_artifacts"][0]
        self.assertEqual(artifact["sha256"], "1cdbe52f7a46531cd9e0eb582f068aeaa3164fd2a725e607eaca5d7e456940af")
        self.assertEqual(artifact["table"], "工作表附表6，全國表；H欄為跌倒(落)。")

    def test_survey_rate_uses_questionnaire_definition_and_preserves_sampling_limits(self):
        stat = self.record["statistics_assessed"][0]
        self.assertEqual(stat["value"]["weighted_percent"], 7.9)
        self.assertEqual(stat["value"]["unweighted_completed_sample"], 6685)
        self.assertEqual(stat["value"]["weighted_sample_count_as_reported"], 4178)
        self.assertIsNone(stat["numerator"])
        self.assertIn("4,178", stat["denominator"])
        self.assertIn("Wt_N", stat["denominator_definition"])
        self.assertIn("不是4,178名實際受訪者", stat["denominator_definition"])
        self.assertIn("明列為「加權樣本數」", stat["denominator_definition"])
        self.assertNotIn("未標明單位", self.review["limits"][0])
        self.assertIn("不是4,178名實際受訪者", self.item["body"])
        self.assertIn("權值加總等於完訪樣本數", stat["denominator_definition"])
        self.assertIn("排除交通事故", stat["event_definition"])
        self.assertIn("2022年底完成", stat["period"])
        self.assertIn("金門、連江以不同抽樣方式另冊分開分析", stat["limitations"])
        self.assertIn("機構住民", stat["limitations"])
        self.assertEqual(
            stat["geographic_scope"],
            "臺灣地區20個縣市主調查（含澎湖）；金門縣與連江縣另冊分開分析，不納入此主表估計",
        )
        self.assertIn("加權調查比例為7.9%", self.item["body"])
        self.assertIn("金門縣、連江縣採不同抽樣與調查方式，另冊分開分析，不包含在這個7.9%估計中", self.item["body"])
        self.assertIn("報告未列符合條件的原始事件人數、標準誤或信賴區間", self.item["body"])
        self.assertNotIn("每6位長者約有1位曾跌倒", self.item["body"])
        artifacts = {item["title"]: item for item in self.bundle["retrieved_artifacts"]}
        report = artifacts["2021年國民健康訪問調查結果報告PDF"]
        questionnaire = artifacts["2021年國民健康訪問調查65歲以上問卷PDF"]
        self.assertEqual(report["bytes"], 12328684)
        self.assertEqual(report["sha256"], "56b8cbad54c3c541e50a23b45706602f1e97a6f86abcbe75c1810a78aff75411")
        self.assertEqual(questionnaire["bytes"], 954080)
        self.assertEqual(questionnaire["sha256"], "0d58188023f395daccabc53b93854c01ed4d2d94ab0447a85730a5eb15a8d9f5")

    def test_head_injury_separates_urgent_ed_assessment_from_119_triggers(self):
        head = self.item["body"].split("## 臺灣頻率與統計口徑", 1)[0]
        self.assertIn("曾短暫失去意識，或對受傷前後的事情出現記憶空白（失憶）", head)
        self.assertIn("即使目前已清醒，也應儘速到急診評估", head)
        self.assertIn("嘔吐（尤其反覆或持續嘔吐）", head)
        self.assertIn("正在使用抗凝血藥、抗血小板藥", head)
        self.assertIn("單用阿斯匹靈也應告知用藥，但不代表一定需要急診或影像檢查", head)
        self.assertIn("立即撥119並依派遣人員指示處理", head)
        self.assertIn("持續嘔吐", head)
        self.assertNotIn("無支撐無法站立", head)
        self.assertIn("不要扶起試站", head)
        self.assertIn("不要自行停藥", head)
        self.assertLess(head.index("應儘速到急診評估"), head.index("立即撥119並依派遣人員指示處理"))
        self.assertIn("ch01_nhi_er_triage_2023", self.item["source_ids"])
        self.assertIn("ch01_nfa_ambulance_guide_2018", self.item["source_ids"])
        nice_check = next(
            check for check in self.review["source_checks"]
            if check["source_id"] == "ch01_nice_head_injury_ng232_2023"
        )
        self.assertIn("受傷前後事件失憶列為社區端轉介急診", nice_check["claim"])
        self.assertIn("CT時限或影像門檻", nice_check["supporting_passage"])
        self.assertNotIn("AI來源核對", self.item["limits"])
        self.assertNotIn("若消防署日後發布", self.item["limits"])
        access = self.bundle["accessibility_findings"]
        nhi = next(row for row in access if row["source_id"] == "ch01_nhi_head_injury_2023")
        self.assertIn("維護頁面外殼", nhi["result"])
        self.assertNotIn("ch01_nhi_head_injury_2023", self.item["source_ids"])
        self.assertIn("ch01_vghtpe_head_injury_2026", self.item["source_ids"])
        self.assertIn("ch01_miaoli_fire_ems_head_injury_2026", self.item["source_ids"])
        nfa_source = self.sources["ch01_nfa_ambulance_guide_2018"]
        self.assertIn("www.nfa.gov.tw/cht/index.php?article_id=3355", nfa_source["url"])
        nfa = next(row for row in self.bundle["retrieved_artifacts"] if "消防救護車使用指南" in row["title"])
        self.assertEqual(nfa["sha256"], "ab49734cd046aa6a8514916e4d4e8b22acc048f546f0aec0de699c78f3ff3a1d")

    def test_append_only_history_and_git_baseline_are_valid(self):
        baseline_register = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:{REGISTER}"], cwd=ROOT, text=True
        ))
        old_rows = baseline_register["substantive_rechecks"]
        rows = self.register["substantive_rechecks"]
        self.assertEqual(rows[:len(old_rows)], old_rows)
        matching = [
            row for row in rows[len(old_rows):]
            if row["id"] == ITEM_ID
            and row.get("reviewed_at") == "2026-12-11"
            and row.get("after_sha256") == self.review["target_sha256"]
        ]
        self.assertEqual(matching, [self.record])
        self.assertEqual(self.record["prior_revision"], BASE)
        self.assertEqual(self.record["new_source_ids"], sorted(NEW_SOURCE_IDS))
        self.assertEqual(self.record["status"], "ai_source_rechecked_professional_pending")
        self.assertFalse(self.record["professional_review"]["obtained"])
        validate_recheck_history(ROOT, self.record, self.item)


if __name__ == "__main__":
    unittest.main()
