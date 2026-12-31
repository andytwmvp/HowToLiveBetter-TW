"""婚姻統計、照顧分工與財產安全的閱讀及來源契約。"""
import hashlib
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    7: ("104,376", "52,140", "8.4年", "不能當成一段婚姻的離婚機率"),
    8: ("無法證明結婚會延壽", "無法換算台灣個人的延壽年數", "支持網絡"),
    9: ("4.41", "1.72", "包含未從事者"),
    10: ("法定財產制", "無償取得", "連帶責任"),
    16: ("自由同意", "110", "113"),
    17: ("42對", "無法推算", "共同諮商可能不適合"),
}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


class RelationshipEvidenceTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {row["id"]: row for row in runtime["items"]}
        sources = {row["id"]: row for row in runtime["sources"]}
        manifest = {row["id"]: row for row in read("localization/manifest.json")["entries"]}
        catalog = (ROOT / "locales/zh-TW/book/ch10/README.md").read_text(encoding="utf-8")
        chapter = (ROOT / "book/10-戀愛和結婚劃不划算.md").read_text(encoding="utf-8")
        for number, phrases in CASES.items():
            key = f"TW-10-{number:03}"
            with self.subTest(id=key):
                item = items[key]
                review = read(f"localization/reviews/{key}.json")
                body = (ROOT / item["target_path"]).read_bytes()
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(digest(body), review["target_sha256"])
                self.assertEqual(manifest[key]["sources"], item["source_ids"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertEqual(item["source_ids"], [row["source_id"] for row in review["source_checks"]])
                self.assertEqual(manifest[key]["verified_at"], review["reviewed_at"])
                section = re.search(rf"^### {number}\. .*?(?=^### |\Z)", chapter, re.M | re.S).group().strip()
                self.assertEqual(digest(section.encode()), review["prior_chapter_draft_sha256"])
                self.assertEqual(digest((ROOT / review["source_bundle_path"]).read_bytes()), review["source_bundle_sha256"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(catalog.count(key + ".md"), 1)
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], item["body"])
                for phrase in phrases:
                    self.assertIn(phrase, item["body"])
                if number in (7, 8, 9):
                    for stat in review["statistics_assessed"]:
                        if number in (7, 8):
                            self.assertTrue(stat["denominator"])
                            self.assertTrue(stat["event_definition"])
                            self.assertTrue(stat["population"])
                        else:
                            self.assertTrue(stat["denominator_definition"])
                        self.assertTrue(stat["limitations"])
                        self.assertTrue(set(stat["source_ids"]).issubset(item["source_ids"]))
                    self.assertTrue(review["statistics_assessed"])
