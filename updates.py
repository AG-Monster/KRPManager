"""Ask GitHub whether a newer KRPManager release has been published."""
import json
import re
import urllib.request

APP_VERSION = "0.3.0"
RELEASES_PAGE = "https://github.com/AG-Monster/KRPManager/releases"
API_URL = "https://api.github.com/repos/AG-Monster/KRPManager/releases"


def number(tag):
    """'v0.2.0' or 'v0.1.0-alpha' -> (0, 2, 0), or None if the tag has no version number."""
    match = re.match(r"v?(\d+)\.(\d+)(?:\.(\d+))?", tag.strip(), re.I)
    return tuple(int(part or 0) for part in match.groups()) if match else None


def newest(releases):
    tags = [r["tag_name"] for r in releases if not r.get("draft") and number(r.get("tag_name", ""))]
    return max(tags, key=number) if tags else None


def check():
    """Return the newer tag, or None if up to date. Raises if GitHub can't be reached."""
    request = urllib.request.Request(API_URL, headers={"User-Agent": "KRPManager",
                                                       "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        tag = newest(json.load(response))
    return tag if tag and number(tag) > number(APP_VERSION) else None
