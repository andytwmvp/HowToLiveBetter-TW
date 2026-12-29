"""核對職災醫療核退與爭議審議的閱讀出口。"""
from body_renderer import body_blocks, reader_visible_text
from review_contract import ROOT, validate_runtime


def check_occup_claim_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {i["id"]: i for i in runtime["items"]}
    sources = {s["id"]: s for s in runtime["sources"]}
    keys = ("TW-19-011", "TW-19-012", "TW-19-013", "TW-19-014", "TW-19-017", "TW-07-013")
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        for target in (url + "index.html", url + "selfcheck.html",
                       (ROOT / "dist/HowToLiveBetter-TW.html").as_uri()):
            page.goto(target, wait_until="domcontentloaded")
            page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
            for key in keys:
                card = page.locator("#" + key)
                assert card.count() == 1, (target, key)
                for block in body_blocks(items[key]):
                    assert reader_visible_text(block["text"]) in card.text_content(), (target, key)
                for sid in items[key]["source_ids"]:
                    assert card.locator("a").evaluate_all(
                        "(xs,u)=>xs.some(a=>a.href===new URL(u).href)", sources[sid]["url"]
                    ), (target, key, sid)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), target
        page.goto(url + "selfcheck.html", wait_until="domcontentloaded")
        page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
        for key in keys:
            page.locator("#q").fill(items[key]["title"])
            card = page.locator("#" + key)
            assert card.count() == 1, key
            card.locator(".seg button.yes").click()
            assert card.locator(".seg button.yes").get_attribute("aria-pressed") == "true"
        page.locator("#reset").click()
    page.set_viewport_size({"width": 1440, "height": 1000})
    return ["職災醫療核退、腦心血管急症、爭議審議與失能給付與就業保險修法兩篇共六篇的桌機、手機、自查及離線閱讀已核對。"]
