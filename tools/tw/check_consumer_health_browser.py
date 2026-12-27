"""消費與用藥指引的桌機、手機、自查及離線閱讀檢查。"""
from body_renderer import body_blocks, reader_visible_text
from review_contract import ROOT, validate_runtime


def check_consumer_health_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {x["id"]: x for x in runtime["items"]}
    sources = {x["id"]: x for x in runtime["sources"]}
    keys = [f"TW-05-{n:03}" for n in (5, 8, 11, 12, 14)]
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
    return ["彩券、遊戲消費、延保、學名藥及飲水五篇已核對桌機、手機、自查與離線閱讀。"]
