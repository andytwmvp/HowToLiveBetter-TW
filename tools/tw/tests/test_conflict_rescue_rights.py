"""三篇暴力現場與施救權益歷史再審的安全與證據契約。"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
from review_contract import ROOT, validate_runtime, validate_entry, publication_report
from retroactive_audit import assert_preserved_or_rechecked
from recheck_history_assertions import assert_historical_recheck_edge

BASE = 'bfc73b30553ec563b162d8ac1e3638fc9c262860'
BATCH_REVISION = 'cb98bb6bd1871948b0abbdfdcf4670228204da4e'
IDS = {f'TW-13-{n:03}' for n in (36, 37, 39)}

class ConflictRescueRightsTests(unittest.TestCase):
    def test_actionable_safety_boundaries(self):
        b = {i['id']: i['body'] for i in validate_runtime()['items']}
        for text in ('七類', '2024年9月', '不要為了保住財物而突然扭打、追趕', '沒有按街道、車站或戶外活動暴露量計算的分母', '不要尾隨'):
            self.assertIn(text, b['TW-13-036'])
        self.assertNotIn('警政服務App', b['TW-13-036'])
        for text in ('第24條', '2023年7月1日', '七類案件數', '不要上前拉架', '心理', '打110', '打119'):
            self.assertIn(text, b['TW-13-037'])
        for text in ('2013-01-18', '非值勤', '第24條', '第176條', '2023-07-01', '免責不是補助'):
            self.assertIn(text, b['TW-13-039'])

    def test_recheck_history_and_body_source_contracts(self):
        rt = validate_runtime()
        items = {i['id']: i for i in rt['items']}
        sources = {s['id']: s for s in rt['sources']}
        records = json.loads((ROOT/'localization/retroactive-review-register-20261019.json').read_text())
        records = {r['id']: r for r in records['substantive_rechecks'] if r.get('reviewed_at') == '2026-10-20'}
        manifest = json.loads((ROOT/'localization/manifest.json').read_text())
        manifest = {e['id']: e for e in manifest['entries']}
        for key in IDS:
            with self.subTest(key=key):
                row = records[key]
                self.assertEqual(git_history.rewritten_revision(row['prior_revision']), BASE)
                assert_historical_recheck_edge(self, ROOT, row, merged_revision=BATCH_REVISION)
                self.assertTrue(validate_entry(manifest[key]))
                review = json.loads((ROOT/f'localization/reviews/{key}.json').read_text())
                raw = (ROOT/items[key]['target_path']).read_bytes()
                self.assertEqual(raw.decode(), items[key]['body'])
                self.assertEqual(hashlib.sha256(raw).hexdigest(), review['target_sha256'])
                self.assertEqual({s['url'] for s in review['source_checks']}, {sources[s]['url'] for s in items[key]['source_ids']})

    def test_original_items_sources_and_publication_limit_preserved(self):
        old = json.loads(subprocess.check_output(['git', 'show', BASE+':localization/tw-edition/runtime.json'], cwd=ROOT))
        rt = validate_runtime()
        items = {i['id']: i for i in rt['items']}
        sources = {s['id']: s for s in rt['sources']}
        self.assertTrue({i['id'] for i in old['items']}.issubset(items))
        for row in old['items']:
            assert_preserved_or_rechecked(self, row, items[row['id']])
        for row in old['sources']:
            self.assertEqual(row, sources[row['id']])
        self.assertFalse(publication_report()['publication_ready'])

    def test_count_scope_and_law_effective_dates(self):
        b = json.loads((ROOT/'localization/conflict-rescue-rights-20261020.json').read_text())
        self.assertEqual(set(b['ai_rechecked_ids']), IDS)
        self.assertEqual(b['new_core_ids'], [])
        self.assertEqual(b['professional_review'], 'pending')
        s = {x['id']:x for x in b['statistics']}
        self.assertEqual(s['violent_cases_2025']['value'],503)
        self.assertEqual(s['robbery_2025']['value'],130)
        self.assertEqual(s['snatch_2025']['value'],118)
        self.assertTrue(all(x['denominator'] is None and x['period']=='2025年' and x['limits'] for x in s.values()))
        self.assertEqual(b['legal_effective_dates']['ems_14_2'],'2013-01-18')
        self.assertEqual(b['legal_effective_dates']['victim_services_compensation'],'2023-07-01')
        self.assertEqual(b['legal_effective_dates']['victim_definition'],'2023-02-10')
        rows = json.loads((ROOT/'localization/retroactive-review-register-20261019.json').read_text())['substantive_rechecks']
        chapter = {i['id'] for i in validate_runtime()['items'] if i['id'].startswith('TW-13-')}
        self.assertEqual(chapter, {r['id'] for r in rows if r['id'].startswith('TW-13-')})
        self.assertTrue(all(r['status']=='ai_source_rechecked_professional_pending' for r in rows))

if __name__ == '__main__':
    unittest.main()
