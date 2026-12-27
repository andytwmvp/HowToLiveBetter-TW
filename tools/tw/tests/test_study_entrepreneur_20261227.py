"""創業貸款與留學資格的閱讀及來源契約。"""
import hashlib
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-31-016": ("600萬元", "0.575個百分點"),
    "TW-32-002": ("11月16日", "I-94", "DSO"),
    "TW-32-005": ("10天內", "實際住址"),
    "TW-32-009": ("驗證", "採認", "正影本相符"),
    "TW-32-010": ("未列名冊", "不保證採認"),
}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


class StudyEntrepreneurTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {row["id"]: row for row in runtime["items"]}
        sources = {row["id"]: row for row in runtime["sources"]}
        manifest = {row["id"]: row for row in read("localization/manifest.json")["entries"]}
        for key, phrases in CASES.items():
            number = int(key[-3:])
            ch = int(key[3:5])
            catalog = (ROOT / f"locales/zh-TW/book/ch{ch:02}/README.md").read_text(encoding="utf-8")
            chapter = next((ROOT / "book").glob(f"{ch:02}-*")).read_text(encoding="utf-8")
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

    def test_coverage_counts_distinct_topics(self):
        coverage = read("localization/tw-edition/coverage.json")
        manifest = read("localization/manifest.json")["entries"]
        all_ids = {entry["id"] for entry in manifest}
        reviewed = {entry["id"] for entry in manifest if entry["status"] == "verified"}
        structured = set()
        for path in (ROOT / "localization/tw-edition/chapters").glob("*.json"):
            chapter = json.loads(path.read_text(encoding="utf-8"))
            structured.update(f"TW-{chapter['chapter']:02}-{row[0]:03}" for row in chapter["entries"])
        markdown = {path.stem for path in (ROOT / "locales/zh-TW/book").glob("ch*/TW-*.md")}
        topics = structured | markdown
        self.assertEqual(coverage["legacy_markdown_draft_entries"], len(markdown))
        self.assertEqual(coverage["unique_draft_entries"], len(topics))
        self.assertEqual(coverage["topics_with_any_content"], len(topics))
        self.assertEqual(coverage["topics_with_unreviewed_content"], len(topics - reviewed))
        self.assertEqual(coverage["entries_without_any_draft"], len(all_ids - topics))
        self.assertEqual(coverage["topics_without_content"], len(all_ids - topics))

    def test_coverage_counts_distinct_topics(self):
        coverage = read("localization/tw-edition/coverage.json")
        manifest = read("localization/manifest.json")["entries"]
        all_ids = {entry["id"] for entry in manifest}
        reviewed = {entry["id"] for entry in manifest if entry["status"] == "verified"}
        structured = set()
        for path in (ROOT / "localization/tw-edition/chapters").glob("*.json"):
            chapter = json.loads(path.read_text(encoding="utf-8"))
            structured.update(f"TW-{chapter['chapter']:02}-{row[0]:03}" for row in chapter["entries"])
        markdown = {path.stem for path in (ROOT / "locales/zh-TW/book").glob("ch*/TW-*.md")}
        topics = structured | markdown
        self.assertEqual(coverage["legacy_markdown_draft_entries"], len(markdown))
        self.assertEqual(coverage["unique_draft_entries"], len(topics))
        self.assertEqual(coverage["topics_with_any_content"], len(topics))
        self.assertEqual(coverage["topics_with_unreviewed_content"], len(topics - reviewed))
        self.assertEqual(coverage["entries_without_any_draft"], len(all_ids - topics))
        self.assertEqual(coverage["topics_without_content"], len(all_ids - topics))
