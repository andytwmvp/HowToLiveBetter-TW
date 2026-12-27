"""Check publication contracts and critical triage boundaries for four safety articles."""
import hashlib
import json
import unittest
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit

SNAPSHOT = "5bff38298fe5817b8364b1e8846260b49080e1dc"


def historical_json(path):
    return json.loads(subprocess.check_output(["git", "show", f"{SNAPSHOT}:{path}"], cwd=ROOT))


CASES = {
    "TW-27-007": ("孕", ("119", "產後", "胎動")),
    "TW-27-008": ("破水", ("119", "臍帶", "不要觸碰")),
    "TW-30-021": ("頭", ("119", "停止", "醫療人員")),
    "TW-33-001": ("脊髓", ("119", "坐直", "導尿管")),
}


class MaternalHeadSpinalSafety(unittest.TestCase):
    def test_published_content_and_sources(self):
        def load(path):
            return json.loads((ROOT / path).read_text(encoding="utf-8"))

        manifest = {e["id"]: e for e in load("localization/manifest.json")["entries"]}
        runtime = load("localization/tw-edition/runtime.json")
        items = {e["id"]: e for e in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        old_items = {i["id"]: i for i in historical_json("localization/tw-edition/runtime.json")["items"]}
        for key, (topic, actions) in CASES.items():
            with self.subTest(key=key):
                entry, item = manifest[key], items[key]
                review = load(f"localization/reviews/{key}.json")
                raw = (ROOT / entry["target_path"]).read_bytes()
                self.assertEqual(entry["status"], "verified")
                self.assertEqual(raw.decode(), item["body"])
                old_review = historical_json(f"localization/reviews/{key}.json")
                self.assertEqual(hashlib.sha256(old_items[key]["body"].encode()).hexdigest(), old_review["target_sha256"])
                audit.assert_preserved_or_rechecked(self, old_items[key], item)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), review["target_sha256"])
                self.assertEqual(entry["sources"], item["source_ids"])
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertEqual({sources[s]["url"] for s in item["source_ids"]},
                                 {s["url"] for s in review["source_checks"]})
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertIn(topic, item["title"])
                for action in actions:
                    self.assertIn(action, item["body"])
                self.assertIn("119", item["body"].split("##", 2)[1])
