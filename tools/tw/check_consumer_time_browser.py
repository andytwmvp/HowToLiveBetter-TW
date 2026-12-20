"""通勤與消費指引的閱讀及搜尋回歸。"""
from review_contract import ROOT, validate_runtime
from body_renderer import body_blocks, reader_visible_text


def check_consumer_time_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {x["id"]: x for x in runtime["items"]}
    sources = {x["id"]: x for x in runtime["sources"]}
    keys = ["TW-04-013", "TW-04-018", "TW-05-001", "TW-05-004", "TW-05-021", "TW-05-023", "TW-05-024"]
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        for target in (url + "index.html", url + "selfcheck.html", (ROOT / "dist/HowToLiveBetter-TW.html").as_uri()):
            page.goto(target, wait_until="domcontentloaded")
            page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
            for key in keys:
                article = page.locator("#" + key)
                assert article.count() == 1, (target, key)
                for block in body_blocks(items[key]):
                    assert reader_visible_text(block["text"]) in article.text_content(), (target, key)
                for sid in items[key]["source_ids"]:
                    assert article.locator("a").evaluate_all("(xs,u)=>xs.some(a=>a.href===u)", sources[sid]["url"]), (key, sid)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), target
        page.goto(url + "selfcheck.html", wait_until="domcontentloaded")
        page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
        for key in keys:
            page.locator("#q").fill(items[key]["title"])
            page.locator("#" + key).wait_for(state="visible")
        page.locator("#reset").click()
    page.set_viewport_size({"width": 1440, "height": 1000})
    return ["通勤、拖延與消費七篇已核對桌機、手機、自查及離線正文與來源。"]
