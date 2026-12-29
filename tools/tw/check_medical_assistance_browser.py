"""核對社福與健保權益正文在網站、自查及離線閱讀的呈現。"""
from body_renderer import body_blocks, reader_visible_text
from review_contract import ROOT, validate_runtime


def check_medical_assistance_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {item['id']: item for item in runtime['items']}
    sources = {source['id']: source for source in runtime['sources']}
    queries = {
        'TW-07-004': '今晚無處可住',
        'TW-07-006': '急難紓困',
        'TW-07-009': '待業期間依法銜接健保',
        'TW-07-010': '重病費用先分健保',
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
            if key == 'TW-07-010':
                card.scroll_into_view_if_needed()
                page.screenshot(path=str(review / f'medical-assistance-{width}.png'), animations='disabled')
        page.locator('#reset').click()
    page.set_viewport_size({'width': 1440, 'height': 1000})
    return ['四篇社福與健保正文、來源、自查及離線閱讀已於桌機與手機核對。']
