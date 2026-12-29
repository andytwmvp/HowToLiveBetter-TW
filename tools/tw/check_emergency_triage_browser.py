"""核對急症求援正文在各閱讀出口的內容與互動。"""
from body_renderer import body_blocks, reader_visible_text
from review_contract import ROOT, validate_runtime


def check_emergency_triage_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {i['id']: i for i in runtime['items']}
    sources = {s['id']: s for s in runtime['sources']}
    queries = {
        'TW-13-003': '突然臉歪、手無力',
        'TW-13-007': '突發胸悶胸痛合併喘',
        'TW-13-019': '疑似一氧化碳中毒先撤離',
        'TW-13-020': '疑似中毒不要催吐',
    }
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({'width': width, 'height': height})
        for target in (url + 'index.html', url + 'selfcheck.html',
                       (ROOT / 'dist/HowToLiveBetter-TW.html').as_uri()):
            page.goto(target, wait_until='domcontentloaded')
            page.wait_for_function('window.TWRuntime && window.TWRuntime.ready')
            for key in queries:
                card = page.locator('#' + key)
                assert card.count() == 1, (target, key)
                for block in body_blocks(items[key]):
                    assert reader_visible_text(block['text']) in card.text_content(), (target, key)
                for sid in items[key]['source_ids']:
                    assert card.locator('a').evaluate_all(
                        '(xs,u)=>xs.some(a=>a.href===new URL(u).href)', sources[sid]['url']
                    ), (target, key, sid)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), target
        page.goto(url + 'selfcheck.html', wait_until='domcontentloaded')
        page.wait_for_function('window.TWRuntime && window.TWRuntime.ready')
        for key, query in queries.items():
            page.locator('#q').fill(query)
            card = page.locator('#' + key)
            assert card.count() == 1, (key, query)
            card.locator('.seg button.yes').click()
            assert card.locator('.seg button.yes').get_attribute('aria-pressed') == 'true'
        page.locator('#reset').click()
    page.set_viewport_size({'width': 1440, 'height': 1000})
    return ['四篇急症正文、來源、自查與離線閱讀已於桌機及手機核對。']
