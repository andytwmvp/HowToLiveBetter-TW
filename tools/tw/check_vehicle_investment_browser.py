"""投資、保險、汽車與旅遊指引的閱讀檢查。"""
from playwright.sync_api import expect
from body_renderer import body_blocks, reader_visible_text
from review_contract import ROOT, validate_runtime


def check_vehicle_investment_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {x["id"]: x for x in runtime["items"]}
    sources = {x["id"]: x for x in runtime["sources"]}
    keys = [f"TW-05-{n:03}" for n in (37, 39, 45, 47, 48, 49, 50)]
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        for target in (url + "index.html", url + "selfcheck.html", (ROOT / "dist/HowToLiveBetter-TW.html").as_uri()):
            page.goto(target, wait_until="domcontentloaded")
            page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
            for key in keys:
                article = page.locator("#" + key)
                assert article.count() == 1, (target, key)
                for block in body_blocks(items[key]):
                    expect(article).to_contain_text(reader_visible_text(block["text"]), timeout=30000)
                for sid in items[key]["source_ids"]:
                    page.wait_for_function("([key,url])=>[...document.getElementById(key).querySelectorAll('a')].some(a=>a.href===url)", arg=[key,sources[sid]["url"]], timeout=30000)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), target
        page.goto(url + "selfcheck.html", wait_until="domcontentloaded")
        page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
        for key in keys:
            page.locator("#q").fill(items[key]["title"])
            page.locator("#" + key).wait_for(state="visible")
            page.locator("#reset").click()
    page.set_viewport_size({"width": 1440, "height": 1000})
    return ["投資、保險、虛擬資產、汽車與旅遊購物七篇已核對桌機、手機、自查與離線閱讀。"]
