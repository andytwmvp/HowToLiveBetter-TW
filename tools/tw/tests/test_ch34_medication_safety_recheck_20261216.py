"""核對第34章用藥安全再審、來源與原始版本。"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime
from retroactive_audit import validate_recheck_history
from content_validation import load_json

def read(path):
    return load_json(ROOT / path)

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

class MedicationSafetyRecheckTests(unittest.TestCase):
    def test_reviewed_content_and_sources(self):
        stage = read('localization/ch34-medication-safety-recheck-20261216.json')
        runtime = validate_runtime()
        items = {x['id']: x for x in runtime['items']}
        sources = {x['id']: x for x in runtime['sources']}
        manifest = {x['id']: x for x in read('localization/manifest.json')['entries']}
        register = read('localization/retroactive-review-register-20261019.json')
        self.assertEqual({x['id'] for x in stage['items']}, {'TW-34-005','TW-34-008','TW-34-012'})
        for row in stage['items']:
            key = row['id']
            with self.subTest(id=key):
                item = items[key]
                review = read('localization/reviews/' + key + '.json')
                self.assertEqual(digest(item['body']), row['after_sha256'])
                self.assertEqual((ROOT / manifest[key]['target_path']).read_text(), item['body'])
                self.assertEqual(review['target_sha256'], row['after_sha256'])
                self.assertEqual(manifest[key]['sources'], item['source_ids'])
                self.assertEqual(item['source_ids'], row['source_ids'])
                self.assertEqual({c['url'] for c in review['source_checks']},
                                 {sources[s]['url'] for s in item['source_ids']})
                self.assertFalse(review['professional_review']['obtained'])
                self.assertIn(row, register['substantive_rechecks'])
                validate_recheck_history(ROOT, row, item)
        pregnancy = items['TW-34-005']['body']
        self.assertIn('滿30週起請勿使用', pregnancy)
        self.assertIn('超過48小時', pregnancy)
        diarrhea = items['TW-34-008']['body']
        self.assertIn('3個月以下嬰兒若發燒', diarrhea)
        self.assertIn('不要等腹瀉滿24小時', diarrhea)
        driving = items['TW-34-012']['body']
        self.assertIn('一小時模擬駕駛', driving)
        self.assertIn('並未將所有抗組織胺一律列為禁藥', driving)
        self.assertIn('不能用來估算臺灣道路事故機率', driving)

if __name__ == '__main__':
    unittest.main()
