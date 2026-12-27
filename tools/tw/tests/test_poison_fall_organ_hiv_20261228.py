"""核對中毒、墜落、器官捐贈與 HIV 再審的讀者內容與歷史契約。"""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
IDS = ("TW-01-031", "TW-01-033", "TW-01-034", "TW-01-035")


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class PoisonFallOrganHivRecheckTests(unittest.TestCase):
    def test_review_matches_reader_and_evidence(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {item["id"]: item for item in runtime["items"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        records = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in IDS:
            with self.subTest(key=key):
                item = items[key]
                row = next(r for r in reversed(records) if r["id"] == key)
                review = read("localization/reviews/" + key + ".json")
                body = (ROOT / item["target_path"]).read_bytes()
                digest = hashlib.sha256(body).hexdigest()
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(digest, row["after_sha256"])
                self.assertEqual(digest, review["source_reviewed_sha256"])
                self.assertEqual(hashlib.sha256(row["previous_body"].encode()).hexdigest(),
                                 row["before_sha256"])
                self.assertEqual(row["source_checks"], review["source_checks"])
                self.assertEqual({sources[s]["url"] for s in item["source_ids"]},
                                 {check["url"] for check in review["source_checks"]})
                self.assertTrue(all(check["accessed_at"] <= review["reviewed_at"]
                                    for check in review["source_checks"]))
                self.assertFalse(review["professional_review"]["obtained"])

    def test_safety_actions_and_evidence_limits(self):
        runtime = read("localization/tw-edition/runtime.json")
        bodies = {item["id"]: item["body"] for item in runtime["items"]}
        for key, terms in {
            "TW-01-031": ("72小時", "24小時", "工作中針扎", "3至12週"),
            "TW-01-033": ("先撥119", "不催吐", "58起", "51／58", "不能推算家庭中毒機率"),
            "TW-01-034": ("撥119", "不隨意搬動", "91人", "105人", "沒有工作者人數或工時分母"),
            "TW-01-035": ("器官不可買賣", "第12條", "結婚二年以上", "結婚滿一年後", "305名", "不能據此證明因果"),
        }.items():
            for term in terms:
                with self.subTest(key=key, term=term):
                    self.assertIn(term, bodies[key])


if __name__ == "__main__":
    unittest.main()
