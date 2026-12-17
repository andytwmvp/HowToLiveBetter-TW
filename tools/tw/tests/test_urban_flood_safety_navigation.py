"""Verify the Taiwan urban-flood guide, evidence bundle, and formal reader outputs."""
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
from publication_growth_test_support import first_publication_ids


BASE = "1e2b1fd84967bd6cb158e509d0ada4045266fb37"
ITEM_ID = "TW-NAV-013"
ARTICLE = "locales/zh-TW/guides/市區淹水與地下空間安全.md"
BUNDLE = "localization/tw-edition/sources/urban-flood-safety-20261214.json"
SOURCE_IDS = {
    "nav13_nfa_flood_guidance",
    "nav13_wra_flood_evacuation_sop_20240606",
    "nav13_wra_flood_potential_map",
    "nav13_ncdr_hazard_map",
    "nav13_wra_flood_potential_dataset",
    "nav13_wra_flood_services",
    "nav13_ncdr_suao_flood_cases_2010_2025",
    "nav13_changhua_underpass_closure_20260831",
    "nav13_nfa_vertical_evacuation_20250924",
    "nav13_nfa_vehicle_water_dispatch",
    "nav13_nfa_119_reporting",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def read_at(revision, path):
    return json.loads(subprocess.check_output(
        ["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT, text=True
    ))


class UrbanFloodSafetyNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime(ROOT)
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.item = cls.items[ITEM_ID]
        cls.review = read_json("localization/reviews/TW-NAV-013.json")
        cls.bundle = read_json(BUNDLE)
        cls.prior_review = read_at("e81d7af79dad3b9e6000b3b94a6cf9574ecd370e", "localization/reviews/TW-NAV-013.json")
        cls.path = ROOT / ARTICLE
        cls.raw = cls.path.read_bytes()
        cls.body = cls.raw.decode("utf-8")

    def test_body_review_runtime_sources_and_bundle_are_hash_bound(self):
        digest = hashlib.sha256(self.raw).hexdigest()
        self.assertEqual(self.item["target_path"], ARTICLE)
        self.assertEqual(self.item["body"], self.body)
        self.assertEqual(self.item["review_status"], "source_checked")
        self.assertEqual(self.item["reviewed_at"], self.review["reviewed_at"])
        self.assertEqual(self.prior_review["reviewed_at"], "2026-12-14")
        self.assertEqual(self.item["review_due_at"], self.review["review_due_at"])
        self.assertEqual(self.prior_review["review_due_at"], "2027-03-14")
        self.assertEqual(self.review["target_sha256"], digest)
        self.assertEqual(self.review["source_reviewed_sha256"], digest)
        self.assertEqual(self.review["source_ids"], self.item["source_ids"])
        self.assertEqual(set(self.prior_review["source_ids"]), SOURCE_IDS)
        self.assertTrue(SOURCE_IDS.issubset(self.item["source_ids"]))
        self.assertEqual(self.prior_review["source_bundle_path"], BUNDLE)
        current_bundle = self.review["source_bundle_path"]
        self.assertEqual(
            self.review["source_bundle_sha256"],
            hashlib.sha256((ROOT / current_bundle).read_bytes()).hexdigest(),
        )
        prior_bundle = read_at("e81d7af79dad3b9e6000b3b94a6cf9574ecd370e", BUNDLE)
        self.assertEqual(git_history.rewritten_revision(prior_bundle["baseline_main_sha"]), BASE)

        reviewed_urls = {row["url"] for row in self.review["source_checks"]}
        runtime_urls = {self.sources[source_id]["url"] for source_id in self.item["source_ids"]}
        body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", self.body))
        bundle_urls = {row[2] for row in self.bundle["sources"]}
        self.assertEqual(reviewed_urls, runtime_urls)
        self.assertEqual(body_urls, runtime_urls)
        self.assertTrue(bundle_urls.issubset(runtime_urls))
        self.assertTrue({self.sources[s]["url"] for s in SOURCE_IDS}.issubset(runtime_urls))
        self.assertEqual(
            {row["source_id"] for row in self.review["source_checks"]}, set(self.item["source_ids"])
        )

    def test_actions_precede_frequency_context_and_preserve_data_limits(self):
        urgent = self.body.index("## 立即有危險時先離開低處並求援")
        stats = self.body.index("## 臺灣案例與發生頻率限制")
        self.assertLess(urgent, stats)
        for phrase in (
            "不要開車、騎機車或步行涉水",
            "不要為了車輛、行李或關閉設備折返",
            "立即撥119",
            "現有公開資料未提供全國一致的地下道通行人次",
            "依派遣員指示處理",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.body)
        suao, underpasses = self.review["statistics_assessed"]
        self.assertEqual(suao["scope"], "宜蘭縣蘇澳鎮；兩次特定颱風事件")
        self.assertIsNone(suao["denominator"])
        self.assertEqual(suao["numerator"]["maximum_flood_depth_m"], [3.3, 2.84])
        self.assertEqual(underpasses["numerator"]["underpasses_closed"], 2)
        self.assertIsNone(underpasses["denominator"])
        self.assertFalse(self.review["professional_review"]["obtained"])
        self.assertTrue(self.review["professional_review"]["required"])
        self.assertNotIn("不要觸碰車體", self.body)

    def test_navigation_addition_does_not_inflate_core_completion_or_copy_reference_content(self):
        baseline_runtime = read_at(BASE, "localization/tw-edition/runtime.json")
        baseline_items = {row["id"]: row for row in baseline_runtime["items"]}
        self.assertNotIn(ITEM_ID, baseline_items)
        current_core = {
            row["id"]: row for row in self.runtime["items"]
            if not row["id"].startswith("TW-NAV-")
        }
        baseline_core = {
            row["id"]: row for row in baseline_items.values()
            if not row["id"].startswith("TW-NAV-")
        }
        self.assertTrue(baseline_core.keys() <= current_core.keys())
        additions = current_core.keys() - baseline_core.keys()
        self.assertTrue(additions <= first_publication_ids(ROOT))
        manifest = {row["id"]: row for row in read_json("localization/manifest.json")["entries"]}
        for item_id in additions:
            item = current_core[item_id]
            self.assertEqual(manifest[item_id]["status"], "verified")
            self.assertEqual(manifest[item_id]["target_path"], item["target_path"])
            self.assertTrue(item["source_ids"])
            self.assertEqual((ROOT / item["target_path"]).read_text(encoding="utf-8"), item["body"])
        for item_id, baseline_item in baseline_core.items():
            with self.subTest(core_id=item_id):
                if current_core[item_id] == baseline_item:
                    continue
                from retroactive_audit import assert_preserved_or_rechecked
                assert_preserved_or_rechecked(self, baseline_item, current_core[item_id])
        self.assertEqual(len(current_core), len(baseline_core) + len(additions))
        manifest_ids = {row["id"] for row in read_json("localization/manifest.json")["entries"]}
        self.assertNotIn(ITEM_ID, manifest_ids)
        self.assertNotIn("doggy8088/HowToLiveBetter", self.body)
        self.assertNotIn("zh-tw/convert.mjs", self.body)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        catalog = (ROOT / "locales/zh-TW/README.md").read_text(encoding="utf-8")
        self.assertIn("[市區淹水與地下空間安全](locales/zh-TW/guides/市區淹水與地下空間安全.md)", readme)
        self.assertIn("[市區淹水與地下空間安全](guides/市區淹水與地下空間安全.md)", catalog)


if __name__ == "__main__":
    unittest.main()
