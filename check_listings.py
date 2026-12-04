#!/usr/bin/env python3
"""
NederWoon new-listing alert -> e-mail. Runs ONCE and exits (meant to be
started on a schedule, e.g. by GitHub Actions). Nothing to edit in this file:
all settings come from environment variables / GitHub secrets.

Required environment variables:
    EMAIL_USER   the Gmail address that sends the mail
    EMAIL_PASS   a Gmail "app password" (NOT your normal password)
    EMAIL_TO     where alerts go (can be the same address)
Optional:
    SEARCH_URL   defaults to the Apeldoorn search page
"""

import json
import os
import re
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

import requests

SEARCH_URL = os.environ.get(
    "SEARCH_URL",
    "https://www.nederwoon.nl/search?search_type=1&city=Apeldoorn+%2815%29",
)
STATE_FILE = Path(__file__).with_name("seen_listings.json")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "nl-NL,nl;q=0.9,en;q=0.8",
}

# Matches e.g. /huurwoning/apeldoorn/39091/studio-prins-willem-alexanderlaan
LISTING_RE = re.compile(r"/huurwoning/([^/\"'\s]+)/(\d+)/([^\"'\s)<>#?]+)")


def fetch_listings() -> dict:
    resp = requests.get(SEARCH_URL, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    found = {}
    for city, lid, slug in LISTING_RE.findall(resp.text):
        found[lid] = {
            "url": f"https://www.nederwoon.nl/huurwoning/{city}/{lid}/{slug}",
            "name": slug.replace("-", " "),
        }
    return found


def send_email(subject: str, body: str) -> None:
    user = os.environ["EMAIL_USER"]
    password = os.environ["EMAIL_PASS"]
    to = os.environ.get("EMAIL_TO", user)

    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(user, password)
        smtp.send_message(msg)


def main() -> int:
    listings = fetch_listings()
    if not listings:
        print("No listings parsed - layout may have changed or access is blocked.")
        return 1

    first_run = not STATE_FILE.exists()
    seen = set()
    if not first_run:
        try:
            seen = set(json.loads(STATE_FILE.read_text()))
        except (json.JSONDecodeError, OSError):
            seen = set()

    new_ids = [i for i in listings if i not in seen]

    if first_run:
        print(f"First run: recording {len(new_ids)} existing listings, no e-mail.")
    else:
        for lid in new_ids:
            info = listings[lid]
            body = (
                f"Nieuwe woning: {info['name']}\n\n"
                f"Bekijk: {info['url']}\n\n"
                f"Bezichtiging aanvragen (log eerst in):\n"
                f"https://www.nederwoon.nl/sighting?id={lid}\n"
            )
            print("NEW:", info["name"])
            send_email(f"Nieuwe woning Apeldoorn: {info['name']}", body)

    if new_ids or first_run:
        STATE_FILE.write_text(json.dumps(sorted(seen | set(new_ids))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
