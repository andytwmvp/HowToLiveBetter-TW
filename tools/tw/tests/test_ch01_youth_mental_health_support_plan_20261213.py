import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
ITEM_ID = "TW-01-032"
SOURCE_ID = "ch01_mohw_mental_support_116_plan_20261208"


def load_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


class YouthMentalHealthSupportPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.article = (ROOT / "locales/zh-TW/book/ch01/TW-01-032.md").read_text(encoding="utf-8")
        cls.manifest = load_json("localization/manifest.json")
        cls.runtime = load_json("localization/tw-edition/runtime.json")
        cls.review = load_json(f"localization/reviews/{ITEM_ID}.json")
        cls.sources = load_json(
            "localization/tw-edition/sources/ch01-youth-mental-health-support-20261213.json"
        )

    def test_2027_announcement_is_distinguished_from_current_2026_rules(self):
        self.assertIn("2026年1月1日至12月31日", self.article)
        self.assertIn("2026年12月8日", self.article)
        self.assertIn("116年度政策規劃", self.article)
        self.assertIn("尚待主管機關公布", self.article)
        self.assertIn("不要直接沿用2026年規則判定是否符合資格", self.article)
        self.assertIn("若有立即生命危險，先撥119", self.article)

    def test_policy_source_is_traceable_through_formal_data(self):
        entry = next(row for row in self.manifest["entries"] if row["id"] == ITEM_ID)
        runtime_item = next(row for row in self.runtime["items"] if row["id"] == ITEM_ID)
        runtime_source = next(row for row in self.runtime["sources"] if row["id"] == SOURCE_ID)
        source_record = next(row for row in self.sources["sources"] if row[0] == SOURCE_ID)
        review_check = next(
            row for row in self.review["source_checks"] if row.get("source_id") == SOURCE_ID
        )

        self.assertIn(SOURCE_ID, entry["sources"])
        self.assertIn(SOURCE_ID, runtime_item["source_ids"])
        self.assertEqual(runtime_source["url"], source_record[2])
        self.assertEqual(review_check["url"], source_record[2])
        self.assertEqual(runtime_item["review_due_at"], "2027-01-15")
        self.assertEqual(self.review["professional_review"]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
