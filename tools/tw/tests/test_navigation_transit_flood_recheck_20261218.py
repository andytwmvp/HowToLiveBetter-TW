"""公共運輸行動電源與淹水車輛逃生的來源及閱讀契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class NavigationTransitFloodRecheck(unittest.TestCase):
    def test_reviewed_bodies_and_sources(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        register = json.loads((ROOT / "localization/retroactive-review-register-20261019.json").read_text())
        for key, terms, new_sources in (
            ("TW-NAV-012", ("搭乘公共運輸", "個別包裝", "航空運輸另有規定"),
             ("nav12_motc_transit_powerbank_20260121", "nav12_nfa_mrt_fire_20260812")),
            ("TW-NAV-013", ("解開安全帶", "打開車窗", "不要等待拖吊"),
             ("nav13_taichung_vehicle_escape_20150521",)),
        ):
            with self.subTest(key=key):
                item = items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                row = next(r for r in reversed(register["substantive_rechecks"]) if r["id"] == key)
                digest = hashlib.sha256(item["body"].encode()).hexdigest()
                self.assertEqual((ROOT / item["target_path"]).read_text(), item["body"])
                self.assertEqual(review["target_sha256"], digest)
                self.assertEqual(row["after_sha256"], digest)
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual({c["url"] for c in review["source_checks"]},
                                 {sources[s]["url"] for s in item["source_ids"]})
                for term in terms:
                    self.assertIn(term, item["body"])
                for source in new_sources:
                    self.assertIn(source, row["new_source_ids"])
                    self.assertIn(sources[source]["url"], item["body"])


if __name__ == "__main__":
    unittest.main()
