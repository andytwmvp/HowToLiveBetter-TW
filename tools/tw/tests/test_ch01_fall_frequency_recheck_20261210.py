"""Protect the latest Taiwan older-adult fall and head-injury review."""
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

BASE = "bc5498dd41286f84242bbe80847e11b583d1c900"
ITEM_ID = "TW-01-013"
NEW_SOURCE_IDS = {
    "ch01_cth_apixaban_head_injury_2025",
    "ch01_cych_head_injury_care_2026",
    "ch01_mohw_ttas_trauma_2016",
    "ch01_tyh_head_injury_risk_factors_2025",
}
REGISTER = "localization/retroactive-review-register-20261019.json"
REVIEW = "localization/reviews/TW-01-013.json"
BUNDLE = "localization/tw-edition/sources/ch01-head-injury-antithrombotic-followup-20261211.json"
STATISTICS_BUNDLE = "localization/tw-edition/sources/ch01-fall-frequency-recheck-20261210.json"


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
        cls.stats_bundle = load_json(STATISTICS_BUNDLE)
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

        artifact = self.stats_bundle["retrieved_artifacts"][0]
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
        artifacts = {item["title"]: item for item in self.stats_bundle["retrieved_artifacts"]}
        report = artifacts["2021年國民健康訪問調查結果報告PDF"]
        questionnaire = artifacts["2021年國民健康訪問調查65歲以上問卷PDF"]
        self.assertEqual(report["bytes"], 12328684)
        self.assertEqual(report["sha256"], "56b8cbad54c3c541e50a23b45706602f1e97a6f86abcbe75c1810a78aff75411")
        self.assertEqual(questionnaire["bytes"], 954080)
        self.assertEqual(questionnaire["sha256"], "0d58188023f395daccabc53b93854c01ed4d2d94ab0447a85730a5eb15a8d9f5")

    def test_head_injury_separates_urgent_ed_assessment_from_119_triggers(self):
        head = self.item["body"].split("## 臺灣頻率與統計口徑", 1)[0]
        self.assertIn("曾短暫失去意識，或對受傷前後的事情出現記憶空白（失憶）", head)
        self.assertIn("即使已恢復，也應儘速到急診評估", head)
        self.assertIn("嘔吐（尤其反覆或持續嘔吐）", head)
        self.assertIn("跌倒無人目擊、長者記不得經過或無法清楚表達時", head)
        self.assertIn("可能有頭部撞擊", head)
        self.assertIn("若有出血性疾病、已知凝血功能異常，或正在使用抗凝血藥", head)
        self.assertIn("即使暫時沒有不適，也建議由成人陪同儘速到急診評估", head)
        self.assertIn("正在使用抗血小板藥的人，也要儘快告知醫療人員並詢問就醫方式", head)
        self.assertIn("若同時使用抗凝血藥、使用兩種以上抗血小板藥", head)
        self.assertIn("由高處跌落、車禍、頭部直接撞上硬物", head)
        self.assertIn("不要等候回覆，儘速到急診評估", head)
        self.assertIn("單獨使用阿斯匹靈也應告知醫療人員，但不代表一定需要急診或影像檢查", head)
        self.assertIn("全國統一、按用藥分層的民眾轉診規則", head)
        self.assertIn("立即撥119並依派遣人員指示處理", head)
        self.assertIn("持續嘔吐", head)
        self.assertNotIn("無支撐無法站立", head)
        self.assertIn("不要扶起試站", head)
        self.assertIn("不要自行停藥", head)
        self.assertLess(head.index("應儘速到急診評估"), head.index("立即撥119並依派遣人員指示處理"))
        self.assertIn("ch01_nhi_er_triage_2023", self.item["source_ids"])
        self.assertIn("ch01_nfa_ambulance_guide_2018", self.item["source_ids"])
        self.assertIn("ch01_cych_head_injury_care_2026", self.item["source_ids"])
        self.assertIn("ch01_mohw_ttas_trauma_2016", self.item["source_ids"])
        self.assertIn("ch01_cth_apixaban_head_injury_2025", self.item["source_ids"])
        self.assertNotIn("ch01_cgmh_tbi_guideline_2021", self.item["source_ids"])
        self.assertIn("ch01_tyh_head_injury_risk_factors_2025", self.item["source_ids"])
        nice_check = next(
            check for check in self.review["source_checks"]
            if check["source_id"] == "ch01_nice_head_injury_ng232_2023"
        )
        self.assertIn("1.2.3–1.2.4", nice_check["claim"])
        self.assertIn("1.5.13另為急診後的CT考量", nice_check["claim"])
        self.assertIn("非臺灣規則", nice_check["claim"])
        self.assertIn("不同照護環節", nice_check["supporting_passage"])
        self.assertIn("CT時限或影像門檻", nice_check["supporting_passage"])
        local_guideline_check = next(
            check for check in self.review["source_checks"]
            if check["source_id"] == "ch01_cych_head_injury_care_2026"
        )
        self.assertIn("凝血功能異常", local_guideline_check["claim"])
        self.assertIn("2026-08-12", local_guideline_check["supporting_passage"])
        self.assertIn("沒有藥物分層或全國院外轉介規則", local_guideline_check["supporting_passage"])
        mohw_triage_check = next(
            check for check in self.review["source_checks"]
            if check["source_id"] == "ch01_mohw_ttas_trauma_2016"
        )
        self.assertIn("到院後", mohw_triage_check["claim"])
        self.assertIn("不是是否由民眾前往急診的指示", mohw_triage_check["supporting_passage"])
        apixaban_check = next(
            check for check in self.review["source_checks"]
            if check["source_id"] == "ch01_cth_apixaban_head_injury_2025"
        )
        self.assertIn("apixaban", apixaban_check["claim"])
        self.assertIn("不能推廣為所有抗凝血藥", apixaban_check["supporting_passage"])
        local_risk_check = next(
            check for check in self.review["source_checks"]
            if check["source_id"] == "ch01_tyh_head_injury_risk_factors_2025"
        )
        self.assertIn("沒有全國轉診規則", local_risk_check["supporting_passage"])
        self.assertIn("單一醫院衛教", local_risk_check["claim"])
        self.assertIn("目前未找到可代表全臺", self.item["body"])
        self.assertIn("未找到可代表全臺", self.review["frequency_assessment"])
        self.assertTrue(any("1994–2002" in note for note in self.bundle["retrieval_notes"]))
        self.assertEqual({row[0] for row in self.bundle["sources"]}, NEW_SOURCE_IDS)
        self.assertEqual(
            {row["source_id"] for row in self.bundle["accessibility_findings"]},
            NEW_SOURCE_IDS,
        )
        self.assertEqual(self.bundle["statistics_assessed"], [])
        self.assertNotIn("AI來源核對", self.item["limits"])
        self.assertNotIn("若消防署日後發布", self.item["limits"])
        access = self.stats_bundle["accessibility_findings"]
        nhi = next(row for row in access if row["source_id"] == "ch01_nhi_head_injury_2023")
        self.assertIn("維護頁面外殼", nhi["result"])
        self.assertNotIn("ch01_nhi_head_injury_2023", self.item["source_ids"])
        self.assertIn("ch01_vghtpe_head_injury_2026", self.item["source_ids"])
        self.assertIn("ch01_miaoli_fire_ems_head_injury_2026", self.item["source_ids"])
        nfa_source = self.sources["ch01_nfa_ambulance_guide_2018"]
        self.assertIn("www.nfa.gov.tw/cht/index.php?article_id=3355", nfa_source["url"])
        nfa = next(row for row in self.stats_bundle["retrieved_artifacts"] if "消防救護車使用指南" in row["title"])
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
        self.assertEqual(git_history.rewritten_revision(self.record["prior_revision"]), BASE)
        self.assertEqual(self.record["new_source_ids"], sorted(NEW_SOURCE_IDS))
        self.assertEqual(self.record["status"], "ai_source_rechecked_professional_pending")
        self.assertFalse(self.record["professional_review"]["obtained"])
        validate_recheck_history(ROOT, self.record, self.item)

    def test_source_records_append_without_reordering_existing_registry(self):
        baseline_runtime = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/runtime.json"],
            cwd=ROOT,
            text=True,
        ))
        previous_sources = baseline_runtime["sources"]
        self.assertEqual(
            self.runtime["sources"][:len(previous_sources)],
            previous_sources,
        )
        appended = self.runtime["sources"][len(previous_sources):]
        expected_order = [row[0] for row in self.bundle["sources"]]
        appended_ids = [source["id"] for source in appended]
        # Later reviews may append sources after this batch. Keep this historical
        # contract focused on the sources introduced by this batch.
        self.assertEqual(appended_ids[:len(expected_order)], expected_order)
        self.assertEqual(set(expected_order), NEW_SOURCE_IDS)


if __name__ == "__main__":
    unittest.main()
