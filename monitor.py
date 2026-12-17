"""Monitor HMS Ewon Flexy 205 EDFS firmware using a browser."""
import os
import re
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

URL = "https://www.hms-networks.com/p/flexy20500-00ma-ewon-flexy-205"
STATE = Path("version.txt")
VERSION = re.compile(r"\b(\d+\.\d+s\d+)\b", re.I)


def key(v):
    return tuple(int(x) for x in re.findall(r"\d+", v))


def extract(text):
    # Require both firmware version and update format in the same table row.
    for line in text.splitlines():
        if "firmware" not in line.lower() or "recovery" in line.lower():
            continue
        if not ("secure firmware update" in line.lower() or "edfs" in line.lower()):
            continue
        found = VERSION.findall(line)
        if found:
            return max(found, key=key)
    # Fallback for table cells extracted as separate lines: inspect rendered rows.
    return None


def latest_firmware():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(locale="en-US", viewport={"width": 1440, "height": 900})
        try:
            page.goto(URL, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(4000)
            # Expand the firmware accordion, if present.
            for locator in [page.get_by_text("Firmware", exact=True), page.get_by_role("button", name="Firmware")]:
                try:
                    if locator.count() and locator.first.is_visible():
                        locator.first.click(timeout=3000)
                        break
                except Exception:
                    pass
            page.wait_for_timeout(3000)
            # Rendered table rows are the most reliable source when cells are separate.
            for frame in page.frames:
                try:
                    rows = frame.locator("tr").all_text_contents()
                    for row in rows:
                        if "firmware" in row.lower() and "recovery" not in row.lower() and ("edfs" in row.lower() or "secure firmware update" in row.lower()):
                            found = VERSION.findall(row)
                            if found:
                                return max(found, key=key)
                    # Some layouts use non-table cards.
                    text = frame.locator("body").inner_text(timeout=5000)
                    candidate = extract(text)
                    if candidate:
                        return candidate
                except Exception:
                    continue
            raise RuntimeError("Version EDFS introuvable apres rendu navigateur. Inspecter la page HMS et ses appels reseau.")
        finally:
            browser.close()


def main():
    previous = STATE.read_text(encoding="utf-8").strip()
    if not VERSION.fullmatch(previous):
        raise ValueError("version.txt doit contenir une version comme 15.1s0")
    latest = latest_firmware()
    print(f"Ewon Flexy 205 : version enregistree={previous}, version HMS={latest}")
    if key(latest) <= key(previous):
        print("Pas de nouvelle version.")
        return
    repository = os.environ["GITHUB_REPOSITORY"]
    token = os.environ["GH_TOKEN"]
    response = requests.post(
        f"https://api.github.com/repos/{repository}/issues",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
        json={
            "title": f"Ewon Flexy 205 - Nouveau firmware {latest}",
            "body": (f"Nouveau firmware EDFS detecte pour Ewon Flexy 205.\n\n"
                     f"Version precedente : {previous}\n\nVersion HMS : {latest}\n\n"
                     f"Source : {URL}\n\nVerifier les release notes avant mise a jour."),
        },
        timeout=30,
    )
    response.raise_for_status()
    print("Issue creee : " + response.json().get("html_url", "OK"))
    STATE.write_text(latest + "\n", encoding="utf-8")
    print("version.txt actualise.")


if __name__ == "__main__":
    main()
