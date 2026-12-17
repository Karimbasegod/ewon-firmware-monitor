"""Monitor Ewon Flexy 205 firmware updates from the official HMS product page."""
import os
import re
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

URL = "https://www.hms-networks.com/p/flexy20500-00ma-ewon-flexy-205"
STATE = Path("version.txt")
VERSION = re.compile(r"\b(\d+\.\d+s\d+)\b", re.I)


def key(v):
    return tuple(int(n) for n in re.findall(r"\d+", v))


def click_first(page, selectors, label):
    for locator in selectors:
        try:
            if locator.count() and locator.first.is_visible():
                locator.first.click(timeout=5000)
                print("Clicked:", label)
                return True
        except Exception:
            pass
    return False


def latest_firmware():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(locale="en-US", viewport={"width": 1440, "height": 900})
        try:
            response = page.goto(URL, wait_until="domcontentloaded", timeout=60000)
            print("HTTP:", response.status if response else "unknown")
            page.wait_for_timeout(2500)
            click_first(page, [page.get_by_role("button", name="Reject All"), page.get_by_text("Reject All", exact=True)], "Reject All cookies")
            page.wait_for_timeout(1200)
            if not click_first(page, [page.get_by_role("tab", name="Support and downloads"), page.get_by_text("Support and downloads", exact=True)], "Support and downloads"):
                raise RuntimeError("Onglet Support and downloads introuvable")
            page.wait_for_timeout(3500)
            # Save the actual state AFTER navigating to Support and downloads.
            Path("hms_diagnostic").mkdir(exist_ok=True)
            page.screenshot(path="hms_diagnostic/after_support_click.png", full_page=True)
            Path("hms_diagnostic/after_support_click.txt").write_text(
                page.locator("body").inner_text(), encoding="utf-8"
            )
            print("Current URL after tab click:", page.url)
            print("Firmware visible in text:", "firmware" in page.locator("body").inner_text().lower())
            if not click_first(page, [page.get_by_role("button", name="Firmware", exact=True), page.get_by_text("Firmware", exact=True)], "Firmware"):
                raise RuntimeError("Rubrique Firmware introuvable")
            page.wait_for_timeout(1500)
            for frame in page.frames:
                for row in frame.locator("tr").all_text_contents():
                    low = row.lower()
                    if "firmware" in low and "recovery" not in low and ("edfs" in low or "secure firmware update" in low):
                        found = VERSION.findall(row)
                        if found:
                            return max(found, key=key)
            # Fallback if the site renders the table without HTML tr elements.
            text = page.locator("body").inner_text()
            match = re.search(r"Firmware\s+(\d+\.\d+s\d+)\s*\(\s*Secure\s+Firmware\s+update\s*\)", text, re.I)
            if match:
                return match.group(1)
            raise RuntimeError("Version EDFS introuvable apres ouverture de la rubrique Firmware")
        finally:
            browser.close()


def main():
    previous = STATE.read_text(encoding="utf-8").strip()
    if not VERSION.fullmatch(previous):
        raise ValueError("version.txt doit contenir une version comme 15.1s0")
    latest = latest_firmware()
    print(f"Ewon Flexy 205 : version enregistree={previous}, version HMS={latest}")
    if key(latest) <= key(previous):
        print("Aucune nouvelle version disponible.")
        return
    repository = os.environ["GITHUB_REPOSITORY"]
    token = os.environ["GH_TOKEN"]
    issue = requests.post(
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
    issue.raise_for_status()
    print("Issue creee : " + issue.json().get("html_url", "OK"))
    STATE.write_text(latest + "\n", encoding="utf-8")
    print("version.txt actualise.")


if __name__ == "__main__":
    main()
