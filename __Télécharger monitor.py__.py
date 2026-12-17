"""Check latest Ewon Flexy 205 EDFS firmware on the HMS product page."""
import os
import re
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

URL = "https://www.hms-networks.com/p/flexy20500-00ma-ewon-flexy-205"
STATE = Path("version.txt")
PATTERN = re.compile(r"\b(\d+\.\d+s\d+)\b", re.I)


def version_key(value):
    return tuple(map(int, re.findall(r"\d+", value)))


def latest_firmware():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(locale="en-US", viewport={"width": 1440, "height": 900})
        try:
            response = page.goto(URL, wait_until="domcontentloaded", timeout=60000)
            print("HTTP status:", response.status if response else "unknown")
            try:
                page.get_by_text("Reject All", exact=True).first.click(timeout=5000)
            except Exception:
                pass

            support = page.locator('button.product-tab[aria-controls="tab-support"]')
            support.wait_for(state="visible", timeout=20000)
            support.click(timeout=10000)
            print("Support and downloads selected")

            downloads = page.locator('#related_documents')
            downloads.wait_for(state="attached", timeout=20000)
            downloads.scroll_into_view_if_needed(timeout=15000)
            page.wait_for_timeout(2500)
            print("Downloads section scrolled into view")

            firmware = downloads.locator('button.section-toggle').filter(
                has=page.locator('h5', has_text=re.compile(r'^Firmware$', re.I))
            )
            firmware.wait_for(state="visible", timeout=30000)
            if firmware.get_attribute("data-open") != "true":
                firmware.click(timeout=10000)
            print("Firmware section opened")

            rows = downloads.locator('tr.documents').filter(
                has=page.locator('span', has_text=re.compile(
                    r'Firmware\s+\d+\.\d+s\d+\s*\(Secure Firmware update\)', re.I
                ))
            )
            rows.first.wait_for(state="visible", timeout=30000)
            versions = []
            for row in rows.all_text_contents():
                if 'recovery' not in row.lower():
                    versions.extend(PATTERN.findall(row))
            if not versions:
                raise RuntimeError("No EDFS firmware version found")
            return max(versions, key=version_key)
        except Exception:
            Path('hms_diagnostic').mkdir(exist_ok=True)
            try:
                page.screenshot(path='hms_diagnostic/monitor_failure.png', full_page=True, timeout=10000)
                Path('hms_diagnostic/monitor_failure.txt').write_text(
                    page.locator('body').inner_text(timeout=10000), encoding='utf-8'
                )
            except Exception as diagnostic_error:
                print('Diagnostic capture failed:', diagnostic_error)
            raise
        finally:
            browser.close()


def main():
    previous = STATE.read_text(encoding='utf-8').strip()
    if not PATTERN.fullmatch(previous):
        raise ValueError('version.txt must contain a firmware version such as 15.1s0')
    latest = latest_firmware()
    print(f'Ewon Flexy 205: stored={previous}; HMS={latest}')
    if version_key(latest) <= version_key(previous):
        print('No newer firmware available')
        return

    repo = os.environ['GITHUB_REPOSITORY']
    token = os.environ['GH_TOKEN']
    result = requests.post(
        f'https://api.github.com/repos/{repo}/issues',
        headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json'},
        json={
            'title': f'Ewon Flexy 205 - Nouveau firmware {latest}',
            'body': (f'Firmware EDFS: {previous} -> {latest}\n\n'
                     f'Source officielle: {URL}\n\n'
                     'Verifier les release notes avant mise a jour.'),
        },
        timeout=30,
    )
    result.raise_for_status()
    print('GitHub Issue created:', result.json().get('html_url', 'OK'))
    STATE.write_text(latest + '\n', encoding='utf-8')
    print('version.txt updated')


if __name__ == '__main__':
    main()
