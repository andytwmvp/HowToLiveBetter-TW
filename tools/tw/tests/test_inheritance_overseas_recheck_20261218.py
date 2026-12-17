"""境外核退與遺囑程序的來源及歷史契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class InheritanceOverseasRecheck(unittest.TestCase):
    def test_current_review_and_sources(self):
        read = lambda p: json.loads((ROOT / p).read_text())
        runtime = read("localization/tw-edition/runtime.json")
        items = {i["id"]: i for i in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key, terms in (
            ("TW-21-004", ("特殊傷病", "投保單位所屬", "1,191元", "7,217元")),
            ("TW-17-002", ("死亡後3個月內", "直系血親", "2027-02-17")),
        ):
            with self.subTest(key=key):
                item = items[key]
                review = read(f"localization/reviews/{key}.json")
                row = next(r for r in reversed(rows) if r["id"] == key)
                digest = hashlib.sha256(item["body"].encode()).hexdigest()
                self.assertEqual((ROOT / item["target_path"]).read_text(), item["body"])
                self.assertEqual(review["target_sha256"], digest)
                self.assertEqual(row["after_sha256"], digest)
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual({c["url"] for c in review["source_checks"]},
                                 {sources[s]["url"] for s in item["source_ids"]})
                for term in terms:
                    self.assertIn(term, item["body"])
        row = next(r for r in reversed(rows) if r["id"] == "TW-21-004")
        self.assertEqual(row["retired_sources"][0]["id"], "ch21_nhi_caps_20261029")
        self.assertIn("ch21_nhi_q4_2026_table", row["source_ids"])


if __name__ == "__main__":
    unittest.main()
