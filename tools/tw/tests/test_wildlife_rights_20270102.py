"""保育、性交易、著作權與理賠再審的具體適用界線。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class WildlifeRightsRecheckTests(unittest.TestCase):
    def test_recheck_preserves_history_and_limits(self):
        runtime = json.loads((ROOT / 'localization/tw-edition/runtime.json').read_text())
        register = json.loads((ROOT / 'localization/retroactive-review-register-20261019.json').read_text())
        items = {item['id']: item for item in runtime['items']}
        cases = {
            'TW-09-014': ('1999', '0800-000-930', '第21條', '第85條', '第15條'),
            'TW-09-023': ('第80條', '第81條', '第91條之一', '第2條', '未滿18歲'),
            'TW-09-024': ('未收費', '第65條', '公開傳輸', '2022年', '施行日期另定'),
            'TW-09-021': ('第339條', '偽造文書', '舊損', '更正', '明知'),
        }
        for key, phrases in cases.items():
            with self.subTest(id=key):
                item = items[key]
                record = next(r for r in reversed(register['substantive_rechecks']) if r['id'] == key)
                self.assertEqual(record['status'], 'ai_source_rechecked_professional_pending')
                self.assertFalse(record['professional_review']['obtained'])
                self.assertEqual(record['after_sha256'], hashlib.sha256(item['body'].encode()).hexdigest())
                self.assertEqual(record['source_ids'], item['source_ids'])
                for phrase in phrases:
                    self.assertIn(phrase, item['body'])
                for retired in record.get('retired_sources', []):
                    self.assertNotIn(retired['id'], item['source_ids'])
                    self.assertTrue(set(retired['replacement_ids']).issubset(item['source_ids']))
