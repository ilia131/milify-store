"""Browser integration with intercepted session APIs and Chromium synthetic media."""
import json
import os
from playwright.sync_api import expect, sync_playwright

origin = os.environ.get("LIVE_TEST_ORIGIN", "http://127.0.0.1:13005")


def run(page):
    state = {"role": None, "refresh": None, "created": 0}
    artist = {"id": 1, "username": "artist", "can_broadcast": True}
    listener = {"id": 2, "username": "listener", "can_broadcast": False}

    def handle(route):
        path = route.request.url.split("/api/")[1]
        if path == "live/session/":
            data = {"csrf": "test-token", "authenticated": bool(state["role"]), "user": state["role"]}
            return route.fulfill(json=data)
        if path == "live/refresh/":
            state["role"] = state["refresh"]
            return route.fulfill(status=200 if state["role"] else 401, json={})
        if path == "live/login/":
            state["role"] = artist if json.loads(route.request.post_data)["email"].startswith("artist") else listener
            return route.fulfill(json={"authenticated": True})
        if path == "logout/":
            state.update(role=None, refresh=None)
            return route.fulfill(status=204)
        if path == "broadcasts/" and route.request.method == "POST":
            state["created"] += 1
        return route.fulfill(status=403, json={"detail": "denied"})

    page.route("**/api/**", handle)
    page.goto(origin + "/dashboard/live")
    expect(page).to_have_url(origin + "/login?next=%2Fdashboard%2Flive")
    expect(page.get_by_role("link", name="ورود").first).to_be_visible()

    def login(role):
        page.get_by_label("ایمیل").fill(f"{role}@example.test")
        page.get_by_label("رمز عبور", exact=True).fill("test-password")
        page.get_by_role("button", name="ورود", exact=True).click()

    login("listener")
    expect(page).to_have_url(origin + "/")
    expect(page.get_by_role("button", name="خروج")).to_be_visible()
    expect(page.get_by_role("link", name="استودیوی پخش")).to_have_count(0)
    page.goto(origin + "/dashboard/live")
    expect(page.locator("main [role=alert]")).to_have_text("استودیو فقط برای حساب هنرمند فعال است.")
    page.goto(origin + "/login")
    expect(page).to_have_url(origin + "/")
    page.get_by_role("button", name="خروج").click()
    expect(page.get_by_role("link", name="ورود")).to_be_visible()

    page.goto(origin + "/login")
    login("artist")
    expect(page).to_have_url(origin + "/dashboard/live")
    state.update(role=None, refresh=artist)
    page.reload()
    expect(page.get_by_role("button", name="شروع لایو")).to_be_visible()
    page.evaluate("""() => {
      const capture = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
      window.denyMedia = true;
      navigator.mediaDevices.getUserMedia = async options => {
        if (window.denyMedia) throw new DOMException('Denied', 'NotAllowedError');
        window.captured = await capture(options);
        return window.captured;
      };
    }""")
    page.get_by_label("عنوان اجرا").fill("تست")
    page.get_by_role("button", name="شروع لایو").click()
    expect(page.get_by_text("مجوز دوربین یا میکروفون داده نشد.")).to_be_visible()
    assert state["created"] == 0
    page.evaluate("window.denyMedia = false")
    page.get_by_role("button", name="شروع لایو").click()
    expect(page.get_by_text("پیش‌نمایش فعال است. ارسال دوربین روی سرور فعال نیست.")).to_be_visible()
    assert page.evaluate("document.querySelector('video').srcObject === window.captured")
    assert state["created"] == 0
    page.get_by_role("button", name="قطع میکروفون").click()
    assert not page.evaluate("window.captured.getAudioTracks()[0].enabled")
    page.get_by_role("button", name="وصل میکروفون").click()
    assert page.evaluate("window.captured.getAudioTracks()[0].enabled")
    page.get_by_role("link", name="دسته‌بندی‌ها").first.click()
    expect(page).to_have_url(origin + "/categories")
    assert page.evaluate("window.captured.getTracks().every(track => track.readyState === 'ended')")
    state.update(role=None, refresh=None)
    page.reload()
    expect(page.get_by_role("link", name="ورود")).to_be_visible()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"), args=[
            "--no-sandbox", "--no-proxy-server", "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
        ])
        context = browser.new_context(permissions=["camera", "microphone"])
        run(context.new_page())
        print("Session, roles and synthetic camera flows passed.")
