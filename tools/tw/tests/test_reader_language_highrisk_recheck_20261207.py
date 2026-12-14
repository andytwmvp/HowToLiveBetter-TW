"""2026-12-07 high-risk reader-language and substantive source recheck."""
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

BASE = "daad98bf599069013b2fdd1d07d325dd5f533cab"
DATE = "2026-12-07"
DUE = "2027-03-07"
IDS = ("TW-13-013", "TW-25-001")
COPY_ID = "TW-07-023"
BATCH = "localization/reader-language-highrisk-recheck-20261207.json"
BUNDLE = "localization/tw-edition/sources/reader-language-highrisk-recheck-20261207.json"
REGISTER = "localization/retroactive-review-register-20261019.json"
NEW_SOURCE_IDS = {
    "care_rabies_aphia_sop_20261207",
    "care_rabies_aphia_20261130",
    "ch25_steps_20261207",
    "ch25_medical_act_76_20261207",
    "ch25_medical_rules_53_20261207",
    "ch25_inquest_20261207",
}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


def git_json(revision, path):
    return json.loads(git_bytes(revision, path))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


class ReaderLanguageHighRiskRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {row["id"]: row for row in cls.runtime["items"]}
        cls.sources = {row["id"]: row for row in cls.runtime["sources"]}
        cls.manifest = {
            row["id"]: row for row in read_json("localization/manifest.json")["entries"]
        }
        cls.reviews = {
            item_id: read_json(f"localization/reviews/{item_id}.json") for item_id in IDS
        }
        cls.register = read_json(REGISTER)
        cls.batch = read_json(BATCH)
        cls.batch_items = {row["id"]: row for row in cls.batch["items"]}
        cls.bundle = read_json(BUNDLE)
        cls.base_runtime = git_json(BASE, "localization/tw-edition/runtime.json")
        cls.base_items = {row["id"]: row for row in cls.base_runtime["items"]}
        cls.base_register = git_json(BASE, REGISTER)
        cls.base_reviews = {
            item_id: git_json(BASE, f"localization/reviews/{item_id}.json")
            for item_id in (*IDS, COPY_ID)
        }

    def test_substantive_rechecks_are_hash_bound_and_append_only(self):
        self.assertEqual(git_history.rewritten_revision(self.batch["baseline_main_sha"]), BASE)
        self.assertEqual(self.batch["reviewed_at"], DATE)
        self.assertEqual(self.batch["review_due_at"], DUE)
        self.assertFalse(self.batch["publication_ready"])
        self.assertEqual(set(self.batch_items), set(IDS))
        self.assertEqual(set(self.batch["new_source_ids"]), NEW_SOURCE_IDS)
        self.assertEqual(
            self.batch["counts_after"]["substantive_rechecks"],
            self.batch["counts_before"]["substantive_rechecks"] + len(IDS),
        )
        self.assertEqual(
            self.batch["counts_after"]["core_reviewed_entries"],
            self.batch["counts_before"]["core_reviewed_entries"],
        )
        self.assertEqual(
            self.batch["counts_after"]["runtime_sources"],
            self.batch["counts_before"]["runtime_sources"] + len(NEW_SOURCE_IDS),
        )
        self.assertEqual(
            self.batch["source_bundle_sha256"], sha256((ROOT / BUNDLE).read_bytes())
        )

        old_rows = self.base_register["substantive_rechecks"]
        rows = self.register["substantive_rechecks"]
        self.assertEqual(rows[: len(old_rows)], old_rows)
        new_rows = [row for row in rows[len(old_rows) :] if row["reviewed_at"] == DATE]
        self.assertEqual([row["id"] for row in new_rows], list(IDS))

        for item_id in IDS:
            with self.subTest(item_id=item_id):
                item = self.items[item_id]
                review = self.reviews[item_id]
                batch_item = self.batch_items[item_id]
                body = (ROOT / item["target_path"]).read_bytes()
                digest = sha256(body)
                self.assertEqual(body.decode("utf-8"), item["body"])
                self.assertEqual(digest, review["target_sha256"])
                self.assertEqual(digest, batch_item["after_sha256"])
                self.assertEqual(review["source_reviewed_sha256"], digest)
                self.assertEqual(review["reviewed_at"], DATE)
                self.assertEqual(review["review_due_at"], DUE)
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertEqual(self.manifest[item_id]["sources"], item["source_ids"])
                self.assertEqual(self.manifest[item_id]["verified_at"], DATE)
                self.assertEqual(self.manifest[item_id]["target_path"], item["target_path"])
                self.assertEqual(item["review_status"], "source_checked")
                self.assertTrue(review["professional_review"]["required"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(review["professional_review"]["status"], "pending")
                refs = set(re.findall(r"\]\((https?://[^)]+)\)", item["body"]))
                source_urls = {self.sources[source_id]["url"] for source_id in item["source_ids"]}
                self.assertEqual(refs, source_urls)
                self.assertEqual(
                    {check["url"] for check in review["source_checks"]}, source_urls
                )
                row = next(
                    r for r in new_rows
                    if r["id"] == item_id and r["after_sha256"] == digest
                )
                self.assertEqual(row["source_checks"], review["source_checks"])
                self.assertEqual(row["source_ids"], item["source_ids"])
                self.assertEqual(
                    batch_item["review_sha256"],
                    sha256((ROOT / f"localization/reviews/{item_id}.json").read_bytes()),
                )
                audit.validate_recheck_history(ROOT, row, item)

    def test_source_bundle_and_frequency_denominators_are_explicit(self):
        self.assertEqual(git_history.rewritten_revision(self.bundle["baseline_main_sha"]), BASE)
        self.assertEqual(self.bundle["checked_at"], DATE)
        self.assertEqual({row[0] for row in self.bundle["sources"]}, NEW_SOURCE_IDS)
        for source_id, title, url, supports in self.bundle["sources"]:
            source = self.sources[source_id]
            self.assertEqual(
                (source["title"], source["url"], source["supports"]),
                (title, url, supports),
            )
        for item_id in IDS:
            stats = self.reviews[item_id]["statistics_assessed"]
            self.assertTrue(stats)
            for statistic in stats:
                for field in (
                    "unit", "period", "geographic_scope", "population", "numerator",
                    "denominator", "denominator_definition", "event_definition",
                    "data_type", "source_ids", "accessed_at", "limitations",
                ):
                    self.assertIn(field, statistic)
                    self.assertIsNotNone(statistic[field], f"{item_id}: {field}")
                self.assertTrue(statistic["limitations"])

        rabies = self.reviews["TW-13-013"]["statistics_assessed"][0]
        self.assertEqual(rabies["value"]["submitted_animal_specimens"], 1406)
        self.assertEqual(rabies["value"]["positive_specimens"], 52)
        self.assertIn("不是所有動物或人類暴露", rabies["denominator"])
        self.assertIn("不是隨機抽樣", rabies["data_type"])
        death = self.reviews["TW-25-001"]["statistics_assessed"][0]
        self.assertEqual(death["value"]["ems_ohca_emergency_successful_cases"], 6301)
        self.assertEqual(death["value"]["discharged_alive"], 1249)
        self.assertIn("一般人口", death["denominator"])

    def test_reader_guidance_preserves_emergency_first_and_legal_scope(self):
        rabies = self.items["TW-13-013"]["body"]
        death = self.items["TW-25-001"]["body"]
        self.assertLess(rabies.index("若有大量出血"), rabies.index("## 成本與可期待的效益"))
        self.assertIn("至少10日", rabies)
        self.assertIn("不要等觀察結果才就醫", rabies)
        self.assertIn("2026年1至11月共檢驗1,406件", rabies)
        self.assertLess(death.index("立即撥119"), death.index("## 死亡確認後的處理"))
        self.assertLess(death.index("## 死亡確認後的處理"), death.index("## 統計背景與解讀"))
        self.assertIn("非病死或可疑為非病死者由檢察官相驗", death)
        self.assertIn("死亡經過不明且有外力或其他疑點", death)
        self.assertNotIn("死因不明或可疑為非病死，向警方報案", death)
        self.assertNotIn("並把急救判斷放在死亡行政處理之前", death)

    def test_reader_copy_correction_replays_without_changing_review_conclusions(self):
        item = self.items[COPY_ID]
        old = self.base_items[COPY_ID]
        cleanup_rows = self.register["reader_copy_cleanups"]
        old_cleanup_rows = self.base_register["reader_copy_cleanups"]
        self.assertEqual(cleanup_rows[: len(old_cleanup_rows)], old_cleanup_rows)
        appended = cleanup_rows[len(old_cleanup_rows) :]
        records = [
            row for row in appended
            if row.get("id") == COPY_ID and git_history.rewritten_revision(row.get("prior_revision")) == BASE
        ]
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["id"], COPY_ID)
        self.assertEqual(git_history.rewritten_revision(record["prior_revision"]), BASE)
        self.assertEqual(record["transform"], "reader_copy_cleanup_v6")
        self.assertEqual(
            record["edits"],
            [{
                "field": "body",
                "from": "住居所地法院、鄉鎮市區調解委員會",
                "to": "其住、居所地的法院或鄉、鎮、市、區調解委員會",
                "occurrences": 1,
            }],
        )
        self.assertTrue(audit.documented_reader_item_cleanup(old, item, record))
        audit.validate_reader_copy_cleanup_history(ROOT, record, item)
        self.assertIn("其住、居所地的法院或鄉、鎮、市、區調解委員會", item["body"])
        self.assertNotIn("住居所地法院", item["body"])
        review = read_json(f"localization/reviews/{COPY_ID}.json")
        previous_review = self.base_reviews[COPY_ID]
        self.assertEqual(review["reviewed_at"], previous_review["reviewed_at"])
        self.assertEqual(review["source_checks"], previous_review["source_checks"])
        self.assertEqual(review["limits"], previous_review["limits"])


if __name__ == "__main__":
    unittest.main()
