"""Run against a local production build in preview mode. Requires playwright + chromium."""
import os
from playwright.sync_api import sync_playwright, expect

origin = os.environ.get("LIVE_TEST_ORIGIN", "http://127.0.0.1:3005")
routes = ["/", "/categories", "/events", "/search", "/artist/kagan", "/live/kagan-session",
          "/studio", "/login", "/register", "/forgot-password"]
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_BIN"), args=["--no-sandbox","--no-proxy-server"])
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    for width in [320, 390, 768, 1440]:
        page.set_viewport_size({"width": width, "height": 900})
        for route in routes:
            assert page.goto(origin + route, wait_until="domcontentloaded").status == 200
            page.evaluate("document.fonts.ready")
            assert page.locator("html").get_attribute("dir") == "rtl"
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width,route)
        print("Ten routes passed at width", width)
    page.goto(origin + "/")
    page.get_by_role("link",name="تماشای اجرا").click()
    page.get_by_role("textbox",name="پیام",exact=True).fill("اجرای آزمایشی")
    page.get_by_role("button",name="ارسال پیام").click()
    expect(page.get_by_role("log")).to_contain_text("اجرای آزمایشی")
    page.get_by_role("button",name="دنبال کردن").click()
    expect(page.get_by_role("button",name="دنبال شده")).to_be_visible()
    page.goto(origin + "/studio")
    page.get_by_label("عنوان اجرا").fill("تمرین")
    page.get_by_role("button",name="شروع تمرین").click()
    expect(page.locator('h2[role=status]')).to_have_text("در حال پخش")
    page.get_by_role("button",name="پایان اجرا").click()
    expect(page.locator('h2[role=status]')).to_have_text("آفلاین")
    page.goto(origin+"/search?q=xxxxxxxxnonesuch")
    expect(page.get_by_text("در حال حاضر موردی برای نمایش وجود ندارد.")).to_be_visible()
    assert not errors, errors
    print("Navigation, local chat, follow, studio lifecycle and empty search passed.")
    browser.close()
