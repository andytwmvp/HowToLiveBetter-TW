"""核對求職、輔具及身分證的正式閱讀、自查及離線內容。"""
from body_renderer import body_blocks, reader_visible_text
from review_contract import ROOT, validate_runtime


def check_job_access_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {i['id']: i for i in runtime['items']}
    sources = {s['id']: s for s in runtime['sources']}
    queries = {
        'TW-07-005': '求職先用免費公立就服',
        'TW-07-008': '身心障礙支持依需求分項申請',
        'TW-07-011': '身分證遺失先掛失',
        'TW-07-012': '特定就業支持先確認方案',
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
            if key == 'TW-07-008':
                card.scroll_into_view_if_needed()
                page.screenshot(path=str(review / f'job-access-{width}.png'), animations='disabled')
        page.locator('#reset').click()
    page.set_viewport_size({'width': 1440, 'height': 1000})
    return ['求職、輔具及證件四篇的桌機、手機、自查及離線閱讀已核對。']
