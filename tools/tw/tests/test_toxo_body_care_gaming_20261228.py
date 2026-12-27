import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class ToxoBodyCareGamingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        cls.items = {item["id"]: item for item in cls.runtime["items"]}

    def test_toxoplasmosis_prevention(self):
        body = self.items["TW-27-017"]["body"]
        for text in ("卵囊", "1至5天", "洗手", "無法估算"):
            self.assertIn(text, body)

    def test_body_dysmorphia_and_caregiving(self):
        self.assertIn("119", self.items["TW-28-008"]["body"])
        self.assertIn("1925", self.items["TW-28-008"]["body"])
        body = self.items["TW-33-004"]["body"]
        for text in ("1966", "0800-507-272", "1.00至2.65", "無法證明"):
            self.assertIn(text, body)

    def test_gaming_function_and_duration(self):
        body = self.items["TW-30-014"]["body"]
        for text in ("無法確診", "12個月", "提早求助"):
            self.assertIn(text, body)
