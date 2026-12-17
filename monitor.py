"""Monitor the Ewon Flexy 205 secure update firmware published by HMS."""
import os
import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup

URL = "https://www.hms-networks.com/p/flexy20500-00ma-ewon-flexy-205"
STATE = Path("version.txt")


def version_key(value):
    return tuple(map(int, re.findall(r"\d+", value)))


def get_latest_version():
    response = requests.get(URL, headers={"User-Agent": "Mozilla/5.0 (compatible; EwonFirmwareMonitor/1.0)"}, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    text = soup.get_text(" ", strip=True)
    # Select only the secure firmware UPDATE, not the secure recovery package.
    pattern = r"Firmware\s+(\d+\.\d+s\d+)\s*\(\s*Secure\s+Firmware\s+update\s*\)"
    versions = re.findall(pattern, text, flags=re.IGNORECASE)
    if not versions:
        raise RuntimeError("Version EDFS introuvable dans le HTML HMS. La page peut charger ses fichiers via JavaScript ou bloquer les robots.")
    return max(versions, key=version_key)


def main():
    if not STATE.exists():
        raise FileNotFoundError("Fichier version.txt absent")
    previous = STATE.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+s\d+", previous, re.IGNORECASE):
        raise ValueError("Format incorrect dans version.txt")
    latest = get_latest_version()
    print(f"Ewon Flexy 205 | version enregistree: {previous} | version HMS: {latest}")
    if version_key(latest) <= version_key(previous):
        print("Aucune version plus recente detectee.")
        return

    repository = os.environ["GITHUB_REPOSITORY"]
    token = os.environ["GH_TOKEN"]
    title = f"Ewon Flexy 205 - Nouveau firmware {latest}"
    body = (f"## Nouveau firmware Ewon Flexy 205\n\n"
            f"- Version precedente : {previous}\n"
            f"- Nouvelle version : {latest}\n"
            f"- Type : Secure Firmware Update (EDFS)\n"
            f"- Source : {URL}\n\n"
            "Verifier les release notes et la compatibilite avant mise a jour.")
    issue = requests.post(
        f"https://api.github.com/repos/{repository}/issues",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
        json={"title": title, "body": body}, timeout=30,
    )
    issue.raise_for_status()
    print(f"Issue creee : {issue.json().get('html_url', 'OK')}")
    STATE.write_text(latest + "\n", encoding="utf-8")
    print("version.txt actualise.")


if __name__ == "__main__":
    main()
