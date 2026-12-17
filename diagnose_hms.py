"""Diagnostic for public HMS product page on GitHub Actions."""
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://www.hms-networks.com/p/flexy20500-00ma-ewon-flexy-205"
out = Path("hms_diagnostic")
out.mkdir(exist_ok=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    page = browser.new_page(locale="en-US", viewport={"width": 1440, "height": 1000})
    response = page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(6000)
    print("HTTP status:", response.status if response else "no response")
    print("Final URL:", page.url)
    print("Page title:", page.title())
    for locator in [page.get_by_text("Support and downloads", exact=True), page.get_by_text("Firmware", exact=True)]:
        try:
            if locator.count() and locator.first.is_visible():
                locator.first.click(timeout=2500)
                page.wait_for_timeout(2500)
        except Exception:
            pass
    page.screenshot(path=str(out / "page.png"), full_page=True)
    # Save visible text only, not cookies, network headers or browser storage.
    text = "\n".join(frame.locator("body").inner_text(timeout=5000) for frame in page.frames)
    (out / "visible_text.txt").write_text(text[:100000], encoding="utf-8")
    print("Firmware occurrences:", text.lower().count("firmware"))
    print("15.1s1 present:", "15.1s1" in text)
    browser.close()
