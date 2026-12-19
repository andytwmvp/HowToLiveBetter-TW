"""核對試賣、量產、職務急救與網店委託文章在閱讀出口的呈現。"""
from review_contract import ROOT, validate_runtime
from body_renderer import body_blocks, reader_visible_text


def check_business_production_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {item["id"]: item for item in runtime["items"]}
    sources = {source["id"]: source for source in runtime["sources"]}
    keys = ("TW-12-018", "TW-12-019", "TW-12-022", "TW-12-024")
    queries = {key: items[key]["title"] for key in keys}
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        for target in (url + "index.html", url + "selfcheck.html", (ROOT / "dist/HowToLiveBetter-TW.html").as_uri()):
            page.goto(target, wait_until="domcontentloaded")
            page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
            for key in queries:
                article = page.locator("#" + key)
                assert article.count() == 1, (target, key)
                for block in body_blocks(items[key]):
                    assert reader_visible_text(block["text"]) in article.text_content(), (target, key)
                for sid in items[key]["source_ids"]:
                    assert article.locator("a").evaluate_all("(xs,u)=>xs.some(a=>a.href===u)", sources[sid]["url"]), (key, sid)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), target
        page.goto(url + "selfcheck.html", wait_until="domcontentloaded")
        page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
        for key, query in queries.items():
            page.locator("#q").fill(query)
            assert page.locator("#" + key).count() == 1, (key, query)
        page.locator("#reset").click()
    page.set_viewport_size({"width": 1440, "height": 1000})
    return ["四篇試賣、量產、職務急救與網店委託文章已核對桌機、手機、自查及離線正文與來源。"]
