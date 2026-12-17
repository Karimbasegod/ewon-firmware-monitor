"""Ewon Flexy 205 firmware watcher. Uses HMS page's verified HTML selectors."""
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


def latest_firmware():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(locale="en-US", viewport={"width": 1440, "height": 900})
        try:
            response = page.goto(URL, wait_until="domcontentloaded", timeout=45000)
            print("HTTP:", response.status if response else "unknown")
            # Dismiss the consent overlay, if shown.
            try:
                page.get_by_text("Reject All", exact=True).first.click(timeout=5000)
            except Exception:
                pass
            # Selectors confirmed in the HMS product page's HTML.
            support = page.locator('button.product-tab[aria-controls="tab-support"]')
            support.wait_for(state="visible", timeout=15000)
            support.click(timeout=10000)
            print("Support and downloads selected")
            firmware = page.locator("button.section-toggle").filter(has=page.locator("h5", has_text=re.compile(r"^Firmware$", re.I)))
            firmware.wait_for(state="visible", timeout=15000)
            if firmware.get_attribute("data-open") != "true":
                firmware.click(timeout=10000)
            print("Firmware section opened")
            # Match the exact EDFS row, excluding recovery files.
            row = page.locator("tr").filter(has=page.locator("span", has_text=re.compile(r"Firmware\s+\d+\.\d+s\d+\s*\(Secure Firmware update\)", re.I)))
            row.first.wait_for(state="visible", timeout=20000)
            rows = row.all_text_contents()
            versions = []
            for text in rows:
                if "recovery" not in text.lower():
                    versions.extend(VERSION.findall(text))
            if not versions:
                raise RuntimeError("Ligne Secure Firmware Update trouvee, mais version absente")
            return max(versions, key=key)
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
        }, timeout=30,
    )
    issue.raise_for_status()
    print("Issue creee : " + issue.json().get("html_url", "OK"))
    STATE.write_text(latest + "\n", encoding="utf-8")
    print("version.txt actualise.")


if __name__ == "__main__":
    main()
