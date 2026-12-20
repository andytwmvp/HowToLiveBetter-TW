"""休閒場所安全、社交與運動防護的閱讀呈現。"""
from review_contract import ROOT, validate_runtime
from body_renderer import body_blocks, reader_visible_text


def check_venue_safety_followup_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {item["id"]: item for item in runtime["items"]}
    sources = {source["id"]: source for source in runtime["sources"]}
    keys = ("TW-22-002", "TW-22-003", "TW-22-004", "TW-22-009", "TW-22-010", "TW-22-012")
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
            assert page.locator("#" + key).count() == 1, key
        page.locator("#reset").click()
    page.set_viewport_size({"width": 1440, "height": 1000})
    return ["休閒場所安全、社交與運動防護六篇已核對桌機、手機、自查與離線正文及來源。"]
