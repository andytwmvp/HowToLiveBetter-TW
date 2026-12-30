"""第1章局限空間與第13章雷擊內容的2026-12-13實質再審契約。"""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from review_contract import ROOT, validate_runtime
from retroactive_audit import validate_recheck_history
from reader_copy_test_support import snapshot_before_later_review


BASE = "279687b2768bf3f5f99ae35cc2ac3342d5e95c92"
DATE = "2026-12-13"
DUE = "2027-03-13"
BATCH_PATH = "localization/ch01-ch13-confined-lightning-recheck-20261213.json"
BUNDLE_PATH = "localization/tw-edition/sources/highrisk-confined-lightning-recheck-20261213.json"
REGISTER_PATH = "localization/retroactive-review-register-20261019.json"
ITEM_IDS = ("TW-01-046", "TW-13-032")
NEW_SOURCE_IDS = {
    "ch01_confined_lienchiang_20261015",
    "lightning_nps_mountain_plan_20260613",
    "lightning_nps_weather_trail_20260608",
    "lightning_hike_open_status_20261213",
    "lightning_hike_county_weather_20261213",
    "lightning_hike_np_weather_20261213",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class ConfinedLightningRecheck20261213Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.manifest = {
            entry["id"]: entry for entry in read_json("localization/manifest.json")["entries"]
        }
        cls.reviews = {
            item_id: read_json(f"localization/reviews/{item_id}.json")
            for item_id in ITEM_IDS
        }
        cls.register = read_json(REGISTER_PATH)
        cls.batch = read_json(BATCH_PATH)
        cls.bundle = read_json(BUNDLE_PATH)
        cls.coverage = read_json("localization/tw-edition/coverage.json")
        cls.batch_items = {item["id"]: item for item in cls.batch["items"]}
        cls.history = {
            item_id: next(
                row for row in reversed(cls.register["substantive_rechecks"])
                if row["id"] == item_id and row["reviewed_at"] == DATE
            )
            for item_id in ITEM_IDS
        }
        cls.base_runtime = json.loads(git_bytes(BASE, "localization/tw-edition/runtime.json"))
        cls.base_manifest = json.loads(git_bytes(BASE, "localization/manifest.json"))
        cls.base_coverage = json.loads(git_bytes(BASE, "localization/tw-edition/coverage.json"))
        cls.base_register = json.loads(git_bytes(BASE, REGISTER_PATH))

    def test_urgent_actions_and_taiwan_context_are_preserved(self):
        confined = self.items["TW-01-046"]["body"]
        lightning = self.items["TW-13-032"]["body"]

        self.assertLess(confined.index("立即在安全處撥打119"), confined.index("事故資料與限制"))
        self.assertIn("不要下去救人、探頭或把上半身伸進去查看", confined)
        self.assertIn("雇主安排勞工進入", confined)
        self.assertIn("住戶可先請施工負責人暫停作業", confined)
        self.assertNotIn("住戶具有法定停工權", confined)
        self.assertIn("一般住戶、管理員及未受訓人員不要自行進槽", confined)
        self.assertIn("社區委外清理化糞池或汙水槽", confined)
        self.assertIn("2024）列出2件重大職災、2人死亡", confined)
        self.assertIn("2026年12月1日公布", confined)
        self.assertIn("3人缺氧死亡", confined)
        self.assertNotIn("進入作業人次分母", confined.split("2026年12月1日公布", 1)[1])

        self.assertIn("聽見雷聲或看到閃電", lightning)
        self.assertIn("登山前先規劃避難與撤退", lightning)
        self.assertIn("下載離線地圖", lightning)
        self.assertIn("https://hike.taiwan.gov.tw/open.aspx", lightning)
        self.assertIn("https://hike.taiwan.gov.tw/information_2.aspx", lightning)
        self.assertIn("https://hike.taiwan.gov.tw/information_3.aspx", lightning)
        self.assertIn("仍須向實際管理機關確認", lightning)
        self.assertIn("國家公園天氣點位也不等同每條步道或山頂的即時天氣", lightning)
        self.assertIn("留守聯絡人", lightning)
        self.assertIn("沒有可將臺灣雷擊傷亡與登山、戲水、戶外運動或通勤暴露人次配對的統計", lightning)
        self.assertIn("無法計算雷擊傷亡發生率", lightning)
        self.assertIn("不是臺灣法定等待時間", lightning)
        self.assertNotIn("臺灣每年約3至4人", lightning)

    def test_review_records_sources_and_append_only_history_match(self):
        baseline_rows = self.base_register["substantive_rechecks"]
        current_rows = self.register["substantive_rechecks"]
        self.assertEqual(current_rows[:len(baseline_rows)], baseline_rows)
        self.assertEqual(git_history.rewritten_revision(self.batch["base_main_sha"]), BASE)
        self.assertEqual(self.batch["checked_at"], DATE)
        self.assertEqual(self.batch["scope"]["core_ids"], list(ITEM_IDS))
        self.assertEqual(self.batch["scope"]["new_core_ids"], [])
        self.assertEqual(set(self.batch_items), set(ITEM_IDS))
        self.assertEqual(set(self.batch["new_source_ids"]), NEW_SOURCE_IDS)
        self.assertEqual({row[0] for row in self.bundle["sources"]}, NEW_SOURCE_IDS)
        self.assertFalse(self.batch["professional_review"]["obtained"])
        self.assertTrue(self.batch["professional_review"]["required"])

        baseline_sources = {source["id"]: source for source in self.base_runtime["sources"]}
        self.assertEqual(
            self.runtime["sources"][:len(self.base_runtime["sources"])],
            self.base_runtime["sources"],
        )
        for source_id in NEW_SOURCE_IDS:
            self.assertNotIn(source_id, baseline_sources)
            source = self.sources[source_id]
            self.assertIn([source["id"], source["title"], source["url"], source["supports"]], self.bundle["sources"])

        for item_id in ITEM_IDS:
            with self.subTest(item_id=item_id):
                snapshot = snapshot_before_later_review(self, item_id, DATE)
                item = snapshot["item"]
                review = snapshot["review"]
                record = self.history[item_id]
                body_path = ROOT / item["target_path"]
                body = item["body"].encode("utf-8")
                body_hash = digest(body)
                base_item = next(row for row in self.base_runtime["items"] if row["id"] == item_id)
                base_manifest = next(row for row in self.base_manifest["entries"] if row["id"] == item_id)
                old_review = git_bytes(BASE, f"localization/reviews/{item_id}.json")

                self.assertEqual(self.batch_items[item_id], record)
                self.assertEqual(git_history.rewritten_revision(record["prior_revision"]), BASE)
                self.assertEqual(record["before_sha256"], digest(base_item["body"].encode("utf-8")))
                self.assertEqual(record["prior_review_sha256"], digest(old_review))
                self.assertEqual(record["after_sha256"], body_hash)
                self.assertEqual(item["body"].encode("utf-8"), body)
                self.assertEqual(review["target_sha256"], body_hash)
                self.assertEqual(review["source_reviewed_sha256"], body_hash)
                self.assertEqual((review["reviewed_at"], review["review_due_at"]), (DATE, DUE))
                self.assertEqual((item["reviewed_at"], item["review_due_at"]), (DATE, DUE))
                self.assertEqual(snapshot["manifest"]["sources"], item["source_ids"])
                self.assertEqual(snapshot["manifest"]["verified_at"], DATE)
                self.assertEqual(self.manifest[item_id]["status"], "verified")
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertEqual(record["source_ids"], item["source_ids"])
                self.assertEqual(review["source_checks"], record["source_checks"])
                self.assertEqual(review["limits"], record["limits"])
                self.assertEqual(review["professional_review"]["obtained"], False)
                self.assertEqual(review["professional_review"]["status"], "pending")
                self.assertEqual(record["source_bundle_path"], BUNDLE_PATH)
                self.assertEqual(record["source_bundle_sha256"], digest((ROOT / BUNDLE_PATH).read_bytes()))

                body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", body.decode("utf-8")))
                source_urls = {self.sources[source_id]["url"] for source_id in item["source_ids"]}
                review_urls = {check["url"] for check in review["source_checks"]}
                self.assertEqual(body_urls, source_urls)
                self.assertEqual(review_urls, source_urls)
                self.assertEqual({check["source_id"] for check in review["source_checks"]}, set(item["source_ids"]))
                for check in review["source_checks"]:
                    self.assertTrue(check["supporting_passage"].startswith("非逐字引文摘要："))
                    self.assertNotIn(check["claim"], check["supporting_passage"])
                    self.assertEqual(check["accessed_at"], DATE)
                    self.assertGreaterEqual(len(check["supporting_passage"]), 50)
                    self.assertTrue(check["retrieval_method"])
                for statistic in review["statistics_assessed"]:
                    for field in ("period", "geographic_scope", "population", "numerator", "denominator", "event_definition", "data_type", "limitations", "accessed_at"):
                        self.assertTrue(statistic[field], (item_id, statistic["topic"], field))
                self.assertEqual(base_manifest["status"], "verified")
                validate_recheck_history(ROOT, record, item, rechecked_item=item)

    def test_dynamic_counts_and_publication_status_match_the_batch(self):
        before = self.batch["counts_before"]
        after = self.batch["counts_after"]
        self.assertEqual(before["core_reviewed_entries"], self.base_coverage["core_reviewed_entries"])
        self.assertEqual(before["runtime_items"], len(self.base_runtime["items"]))
        self.assertEqual(before["runtime_sources"], len(self.base_runtime["sources"]))
        self.assertEqual(before["source_registry"], self.base_coverage["registry_sources"])
        self.assertEqual(before["json_files_checked"], self.base_coverage["json_files_checked"])
        self.assertEqual(before["substantive_rechecks"], len(self.base_register["substantive_rechecks"]))
        self.assertEqual(after["core_reviewed_entries"], before["core_reviewed_entries"])
        self.assertEqual(after["runtime_items"], before["runtime_items"])
        self.assertEqual(after["runtime_sources"], before["runtime_sources"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["source_registry"], before["source_registry"] + len(NEW_SOURCE_IDS))
        self.assertEqual(after["json_files_checked"], before["json_files_checked"] + 2)
        self.assertEqual(after["substantive_rechecks"], before["substantive_rechecks"] + len(ITEM_IDS))
        self.assertGreaterEqual(len(self.runtime["items"]), after["runtime_items"])
        self.assertGreaterEqual(len(self.runtime["sources"]), after["runtime_sources"])
        self.assertGreaterEqual(self.coverage["registry_sources"], after["source_registry"])
        self.assertGreaterEqual(self.coverage["json_files_checked"], after["json_files_checked"])
        self.assertGreaterEqual(len(self.register["substantive_rechecks"]), after["substantive_rechecks"])
        self.assertGreaterEqual(self.coverage["core_reviewed_entries"], after["core_reviewed_entries"])
        self.assertFalse(self.coverage["publication_ready"])
        self.assertFalse(self.batch["publication_ready"])


if __name__ == "__main__":
    unittest.main()
