"""Collectors: pull raw listings from each source and normalize them to one shape."""
import re
import time

import requests

SIMPLIFY_URL = (
    "https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/"
    "dev/.github/scripts/listings.json"
)
ZAPPLY_URL = "https://raw.githubusercontent.com/zapplyjobs/Internships-2027/main/README.md"

TERM_RE = re.compile(r"\b(Spring|Summer|Fall|Winter)\s*'?\s*(20\d\d)\b", re.I)


def _get(url):
    r = requests.get(url, timeout=60, headers={"User-Agent": "internship-finder"})
    r.raise_for_status()
    return r


def fetch_simplify():
    """Simplify's structured feed. Returns every listing (active and closed)."""
    out = []
    for x in _get(SIMPLIFY_URL).json():
        if not x.get("is_visible", True):
            continue
        terms = [t for t in (x.get("terms") or []) if t and t != "N/A"]
        out.append({
            "id": "s:" + x["id"],
            "source": "Simplify",
            "company": x.get("company_name", "").strip(),
            "title": x.get("title", "").strip(),
            "locations": x.get("locations") or [],
            "terms": terms,
            "degrees": x.get("degrees") or [],
            "url": x.get("url", ""),
            "posted": int(x.get("date_posted") or 0),
            "active": bool(x.get("active")),
            "category": x.get("category", ""),
        })
    return out


_ROW = re.compile(
    r"^\| \*\*(?P<company>.+?)\*\* \| (?P<title>.*?) \| (?P<loc>.*?) \| (?P<posted>.*?) \| "
    r"(?P<visa>.*?) \| \[.*?\]\((?P<url>[^)]+)\) \|\s*$"
)
_AGE = re.compile(r"^(\d+)\s*(m|h|d|w|mo)$")
_AGE_SECONDS = {"m": 60, "h": 3600, "d": 86400, "w": 604800, "mo": 2592000}


def _age_to_epoch(text, now):
    m = _AGE.match(text.strip())
    if not m:
        return 0
    return int(now - int(m.group(1)) * _AGE_SECONDS[m.group(2)])


def fetch_zapply():
    """Zapply's README only shows the newest 100 rows per section, so this is
    polled often and merged into the running store (see run.py)."""
    now = time.time()
    section = ""
    out = []
    for line in _get(ZAPPLY_URL).text.splitlines():
        if "<summary>" in line:
            section = re.sub(r"<[^>]+>|[^\w&,' ]", "", line).strip()
            continue
        m = _ROW.match(line)
        if not m:
            continue
        url = m["url"]
        slug = url.split("?")[0].rstrip("/").rsplit("/", 1)[-1]
        title = m["title"].strip()
        out.append({
            "id": "z:" + slug,
            "source": "Zapply",
            "company": m["company"].strip(),
            "title": title,
            "locations": [m["loc"].strip()],
            "terms": [f"{a.title()} {b}" for a, b in TERM_RE.findall(title)],
            "degrees": [],
            "url": url,
            "posted": _age_to_epoch(m["posted"], now),
            "active": True,
            "category": section,
        })
    return out
