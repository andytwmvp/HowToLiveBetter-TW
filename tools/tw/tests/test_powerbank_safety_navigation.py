"""行動電源補充指引的來源、急難步驟與閱讀入口契約。"""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from ci_language_policy import audit_drafts
import retroactive_audit as audit
from publication_growth_test_support import (
    assert_coverage_matches_first_publications,
    first_publication_ids,
)
from review_contract import ROOT, validate_runtime


BASE = "bbe1f7c2e7ffd43fd59efd0ffd3757832ac209aa"
ITEM_ID = "TW-NAV-012"
SOURCE_BUNDLE = "localization/tw-edition/sources/powerbank-safety-20261207.json"
SOURCE_IDS = {
    "nav12_tpe_powerbank_fire_stats_20261120",
    "nav12_bsmi_powerbank_sample_20251021",
    "nav12_bsmi_powerbank_lookup_20261204",
    "nav12_bsmi_powerbank_recalls_20261204",
    "nav12_moenv_battery_recycling_20261110",
    "nav12_bsmi_powerbank_inspection_rule_20261117",
}
FIRST_PUBLICATION_IDS = first_publication_ids(ROOT)


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def read_at(revision, path):
    return json.loads(subprocess.check_output(
        ["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT, text=True
    ))


class PowerbankSafetyNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime(ROOT)
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.sources = {source["id"]: source for source in cls.runtime["sources"]}
        cls.item = cls.items[ITEM_ID]
        cls.review = read_json("localization/reviews/TW-NAV-012.json")
        cls.bundle = read_json(SOURCE_BUNDLE)
        cls.prior_review = read_at("e81d7af79dad3b9e6000b3b94a6cf9574ecd370e", "localization/reviews/TW-NAV-012.json")
        cls.markdown_path = ROOT / cls.item["target_path"]
        cls.markdown_bytes = cls.markdown_path.read_bytes()
        cls.markdown = cls.markdown_bytes.decode("utf-8")

    def test_body_runtime_review_and_source_records_are_synchronized(self):
        digest = hashlib.sha256(self.markdown_bytes).hexdigest()
        self.assertEqual(self.markdown, self.item["body"])
        self.assertEqual(self.item["review_status"], "source_checked")
        self.assertEqual(self.item["reviewed_at"], self.review["reviewed_at"])
        self.assertEqual(self.prior_review["reviewed_at"], "2026-12-07")
        self.assertEqual(self.item["review_due_at"], self.review["review_due_at"])
        self.assertEqual(self.prior_review["review_due_at"], "2027-03-07")
        self.assertEqual(self.review["target_sha256"], digest)
        self.assertEqual(self.review["source_reviewed_sha256"], digest)
        self.assertEqual(self.review["source_ids"], self.item["source_ids"])
        self.assertEqual(set(self.prior_review["source_ids"]), SOURCE_IDS)
        self.assertTrue(SOURCE_IDS.issubset(self.item["source_ids"]))
        self.assertEqual(self.prior_review["source_bundle_path"], SOURCE_BUNDLE)
        current_bundle = self.review["source_bundle_path"]
        self.assertEqual(
            self.review["source_bundle_sha256"],
            hashlib.sha256((ROOT / current_bundle).read_bytes()).hexdigest(),
        )
        prior_bundle = read_at("e81d7af79dad3b9e6000b3b94a6cf9574ecd370e", SOURCE_BUNDLE)
        self.assertEqual(git_history.rewritten_revision(prior_bundle["baseline_main_sha"]), BASE)

        review_urls = {row["url"] for row in self.review["source_checks"]}
        runtime_urls = {self.sources[source_id]["url"] for source_id in self.item["source_ids"]}
        body_urls = set(re.findall(r"\]\((https?://[^)]+)\)", self.markdown))
        self.assertEqual(review_urls, runtime_urls)
        self.assertEqual(body_urls, runtime_urls)
        self.assertEqual(
            {row["source_id"] for row in self.review["source_checks"]}, set(self.item["source_ids"])
        )

    def test_supplemental_guide_is_linked_and_other_changes_are_accounted_for(self):
        manifest = read_json("localization/manifest.json")
        coverage = read_json("localization/tw-edition/coverage.json")
        base_manifest = read_at(BASE, "localization/manifest.json")
        base_coverage = read_at(BASE, "localization/tw-edition/coverage.json")
        register = read_json("localization/retroactive-review-register-20261019.json")
        self.assertNotIn(ITEM_ID, {row["id"] for row in manifest["entries"]})
        current_entries = {row["id"]: row for row in manifest["entries"]}
        baseline_entries = {row["id"]: row for row in base_manifest["entries"]}
        self.assertEqual(set(current_entries), set(baseline_entries))
        changed_entry_ids = set()
        rechecks_by_id = {}
        for row in register["substantive_rechecks"]:
            rechecks_by_id.setdefault(row["id"], []).append(row)
        for item_id, baseline_entry in baseline_entries.items():
            current_entry = current_entries[item_id]
            if current_entry == baseline_entry:
                continue
            if item_id in FIRST_PUBLICATION_IDS:
                with self.subTest(first_publication=item_id):
                    changed_fields = {
                        key
                        for key in baseline_entry
                        if baseline_entry[key] != current_entry.get(key)
                    }
                    self.assertEqual(
                        changed_fields,
                        {"sources", "status", "target_path", "treatment", "verified_at"},
                    )
                    self.assertEqual(baseline_entry["status"], "pending")
                    self.assertEqual(current_entry["status"], "verified")
                    self.assertEqual(current_entry["treatment"], "taiwan_independent_rewrite")
                    review = read_json(f"localization/reviews/{item_id}.json")
                    runtime_item = self.items[item_id]
                    body = (ROOT / current_entry["target_path"]).read_bytes()
                    digest = hashlib.sha256(body).hexdigest()
                    self.assertEqual(current_entry["sources"], review["source_ids"])
                    self.assertEqual(runtime_item["source_ids"], current_entry["sources"])
                    self.assertEqual(runtime_item["body"].encode("utf-8"), body)
                    if item_id in {"TW-34-006", "TW-34-009", "TW-03-008", "TW-03-026"}:
                        revision = ("fb3348afeb599bfeba7e268320da06c82bcc6b6e"
                                    if item_id.startswith("TW-03-") else
                                    "c43c0752279dd4f176937bae379830cd423c9cee")
                        snapshot = read_at(revision, "localization/tw-edition/runtime.json")
                        first = next(row for row in snapshot["items"] if row["id"] == item_id)
                        audit.assert_preserved_or_rechecked(self, first, runtime_item)
                        review = read_at(revision, f"localization/reviews/{item_id}.json")
                        digest = hashlib.sha256(first["body"].encode("utf-8")).hexdigest()
                    self.assertIsNone(review["before_sha256"])
                    self.assertEqual(review["after_sha256"], digest)
                    self.assertEqual(review["target_sha256"], digest)
                    self.assertEqual(review["source_reviewed_sha256"], digest)
                    # First publication may be followed by a substantive review.
                    # Verify the original publication snapshot above and the
                    # complete recorded chain to the current runtime separately.
                    if item_id in rechecks_by_id:
                        audit.assert_preserved_or_rechecked(self, first, runtime_item)
                        self.assertTrue(any(r["after_sha256"] == hashlib.sha256(body).hexdigest()
                                            for r in rechecks_by_id[item_id]))
                continue
            changed_entry_ids.add(item_id)
            with self.subTest(rechecked_item=item_id):
                changed_fields = {
                    key
                    for key in baseline_entry
                    if baseline_entry[key] != current_entry.get(key)
                }
                self.assertLessEqual(changed_fields, {"sources", "verified_at"})
                self.assertEqual(current_entry["target_path"], baseline_entry["target_path"])
                self.assertEqual(current_entry["status"], baseline_entry["status"])
                body = (ROOT / current_entry["target_path"]).read_bytes()
                digest = hashlib.sha256(body).hexdigest()
                review = read_json(f"localization/reviews/{item_id}.json")
                runtime_item = self.items[item_id]
                self.assertEqual(current_entry["verified_at"], review["reviewed_at"])
                self.assertEqual(current_entry["sources"], review["source_ids"])
                self.assertEqual(runtime_item["body"].encode("utf-8"), body)
                self.assertEqual(runtime_item["source_ids"], current_entry["sources"])
                self.assertEqual(review["target_sha256"], digest)
                self.assertTrue(
                    any(
                        record.get("after_sha256") == digest
                        and record.get("review_path") == f"localization/reviews/{item_id}.json"
                        for record in rechecks_by_id.get(item_id, [])
                    ),
                    f"{item_id} changed without a matching append-only recheck",
                )
        self.assertEqual(coverage, audit_drafts())
        assert_coverage_matches_first_publications(self, coverage, base_coverage, ROOT)

        root_readme = (ROOT / "README.md").read_text(encoding="utf-8")
        catalog = (ROOT / "locales/zh-TW/README.md").read_text(encoding="utf-8")
        self.assertIn(
            "[行動電源安全](locales/zh-TW/guides/行動電源安全.md)", root_readme
        )
        self.assertIn("[行動電源安全](guides/行動電源安全.md)", catalog)
        self.assertTrue(self.markdown_path.is_file())

        baseline_runtime = read_at(BASE, "localization/tw-edition/runtime.json")
        baseline_items = {row["id"]: row for row in baseline_runtime["items"]}
        current_items = {
            row["id"]: row
            for row in self.runtime["items"]
            if row["id"] not in FIRST_PUBLICATION_IDS | {ITEM_ID}
        }
        baseline_item_ids = set(baseline_items)
        added_navigation_ids = set(current_items) - baseline_item_ids
        self.assertTrue(
            all(item_id.startswith("TW-NAV-") for item_id in added_navigation_ids),
            added_navigation_ids,
        )
        current_items = {
            item_id: item for item_id, item in current_items.items()
            if item_id in baseline_item_ids
        }
        self.assertEqual(set(current_items), baseline_item_ids)
        changed_runtime_ids = {
            item_id
            for item_id, baseline_item in baseline_items.items()
            if current_items[item_id] != baseline_item
        }
        cleanup_ids = {
            row["id"]
            for row in register["reader_copy_cleanups"]
            if row.get("id") in changed_runtime_ids
            and row.get("after_reader_sha256")
            == audit._reader_fields_sha256(current_items[row["id"]])
        }
        substantive_recheck_ids = {
            item_id
            for item_id in changed_runtime_ids
            if any(
                record.get("id") == item_id
                and record.get("after_sha256")
                == hashlib.sha256(
                    current_items[item_id]["body"].encode("utf-8")
                ).hexdigest()
                and record.get("review_path")
                == f"localization/reviews/{item_id}.json"
                for record in register["substantive_rechecks"]
            )
        }
        self.assertEqual(
            changed_runtime_ids,
            changed_entry_ids | cleanup_ids | substantive_recheck_ids,
        )

        baseline_sources = {row["id"]: row for row in baseline_runtime["sources"]}
        current_sources = {row["id"]: row for row in self.runtime["sources"]}
        baseline_source_ids = set(baseline_sources)
        self.assertTrue(baseline_source_ids.issubset(current_sources))
        for source_id, baseline_source in baseline_sources.items():
            self.assertEqual(current_sources[source_id], baseline_source, source_id)
        self.assertTrue(baseline_item_ids.isdisjoint({ITEM_ID}))
        self.assertTrue(baseline_source_ids.isdisjoint(SOURCE_IDS))

    def test_emergency_actions_precede_statistics_and_preserve_denominator_limits(self):
        emergency = self.markdown.index("## 正在冒煙、異常發燙或起火")
        statistics = self.markdown.index("## 臺灣事故資料與適用限制")
        self.assertLess(emergency, statistics)
        for phrase in ("立即遠離", "提醒周遭的人避開", "撥打119", "不要拿起、搬動"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.markdown[:statistics])

        incidents, powerbank_share, sample = self.review["statistics_assessed"]
        self.assertEqual((incidents["period"], incidents["scope"]),
                         ("2021-01-01至2026-10-31", "臺北市"))
        self.assertEqual(incidents["numerator"], {
            "fire_incidents": 258,
            "injuries": 27,
            "deaths": 2,
        })
        self.assertIsNone(incidents["denominator"])
        self.assertIn("行政", incidents["data_type"])
        self.assertIn("不能推算個人風險", incidents["limitations"])
        self.assertEqual(powerbank_share["numerator"]["reported_share_percent"], 29.1)
        self.assertEqual(
            powerbank_share["denominator"],
            {"lithium_battery_related_fire_incidents": 258},
        )
        self.assertIsNone(powerbank_share["numerator"]["exact_powerbank_incident_count_reported"])
        self.assertIn("行政事故比例", powerbank_share["data_type"])
        self.assertIn("不能推算個人風險", powerbank_share["limitations"])
        self.assertIn("29.1%是事故組成比例，不是行動電源使用者的起火機率", self.markdown)
        self.assertIn("不能當成行動電源單獨統計", self.markdown)
        self.assertIn(
            "冒煙、異常發燙、起火或有異常氣體噴出時，立即遠離",
            self.markdown[:statistics],
        )
        self.assertIn("同時通知站務、司機或場域人員", self.markdown[:statistics])
        self.assertEqual(self.bundle["statistics_assessed"], self.review["statistics_assessed"])

        self.assertEqual(sample["denominator"], {"sampled_products": 10})
        self.assertEqual(sample["numerator"]["labeling_checks_noncompliant"], 5)
        self.assertIn("10款樣本", sample["limitations"])
        self.assertIn("不能推算整體市場不合格率或火災發生率", self.markdown)

    def test_recycling_steps_and_inspection_rule_dates_are_explicit(self):
        self.assertIn("不要丟進一般垃圾或垃圾車", self.markdown)
        self.assertIn("交給清潔隊資源回收車隨車人員", self.markdown)
        self.assertIn("不要把膠帶塞入充電孔", self.markdown)
        check = self.review["legal_temporal_checks"][0]["checks"][0]
        amendment = check["relevant_provision_amendments"][0]
        self.assertEqual(amendment["promulgated_at"], "2026-11-17")
        self.assertEqual(amendment["effective_at"], "2026-11-17")
        self.assertIn("網頁刊登日為2026-11-19", amendment["basis"])
        self.assertEqual(self.review["professional_review"]["status"], "pending")
        self.assertFalse(self.review["professional_review"]["obtained"])


if __name__ == "__main__":
    unittest.main()
