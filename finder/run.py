"""Pipeline: fetch -> merge into running store -> filter -> score -> docs/data.json."""
import datetime as dt
import json
import os
import re
import time
from pathlib import Path

from . import filters, score, sources

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "data" / "store.json"
CACHE = ROOT / "data" / "score_cache.json"
OUT = ROOT / "docs" / "data.json"
PROFILE = ROOT / "profile.md"

ZAPPLY_KEEP_DAYS = 45      # Zapply rows vanish from its README when newer ones push them out
CLOSED_KEEP_DAYS = 30      # keep closed roles visible for a while so statuses don't vanish


def _load(path, default):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _dedupe_key(r):
    title = re.sub(r"\(?\b(spring|summer|fall|winter)\s*20\d\d\b\)?|\b20\d\d\b", "", r["title"], flags=re.I)
    return _norm(r["company"]) + "|" + _norm(title)[:60]


def main(offline_simplify=None, offline_zapply=None):
    now = int(time.time())
    store = _load(STORE, {})

    fetched = []
    for name, fn, offline in (("Simplify", sources.fetch_simplify, offline_simplify),
                              ("Zapply", sources.fetch_zapply, offline_zapply)):
        try:
            recs = offline() if offline else fn()
            print(f"{name}: {len(recs)} listings")
            fetched.append((name, recs))
        except Exception as e:  # one source failing shouldn't kill the run
            print(f"{name} failed: {e}")

    for name, recs in fetched:
        seen = set()
        for r in recs:
            seen.add(r["id"])
            if not r["active"] and r["id"] not in store:
                continue  # already closed before we ever saw it
            old = store.get(r["id"], {})
            r["first_seen"] = old.get("first_seen", now)
            r["last_seen"] = now
            if not r["active"] and old.get("active", True):
                r["closed_at"] = now
            elif not r["active"]:
                r["closed_at"] = old.get("closed_at", now)
            store[r["id"]] = r
        if name == "Simplify":
            for k, r in store.items():
                if r["source"] == "Simplify" and k not in seen and r.get("active"):
                    r["active"], r["closed_at"] = False, now

    # Age out old rows so the store stays small.
    for k in list(store):
        r = store[k]
        if r["source"] == "Zapply" and now - r["last_seen"] > ZAPPLY_KEEP_DAYS * 86400:
            del store[k]
        elif not r.get("active") and now - r.get("closed_at", now) > CLOSED_KEEP_DAYS * 86400:
            del store[k]

    # Eligibility.
    eligible = []
    for r in store.values():
        ok, flags, ms = filters.check(r, now)
        if ok:
            eligible.append(dict(r, flags=flags, metros=ms))

    # Cross-source dedupe: prefer Simplify (direct link, degree data).
    by_key = {}
    for r in sorted(eligible, key=lambda r: r["source"] != "Simplify"):
        by_key.setdefault(_dedupe_key(r), r)
    eligible = list(by_key.values())

    # Relevance.
    profile = os.environ.get("SCORING_PROFILE") or (PROFILE.read_text() if PROFILE.exists() else "")
    cache = _load(CACHE, {})
    used_claude = score.score_all(eligible, profile, cache)
    keep = [r for r in eligible if r["tier"] in ("A", "B", "C")]

    fields = ("id", "source", "company", "title", "url", "locations", "metros", "terms",
              "tier", "why", "flags", "posted", "first_seen", "active")
    keep.sort(key=lambda r: ("ABC".index(r["tier"]), -(r.get("posted") or r["first_seen"])))
    out = {
        "generated": dt.datetime.fromtimestamp(now, dt.timezone.utc).isoformat(),
        "scored_by": "claude" if used_claude else "rules",
        "counts": {t: sum(r["tier"] == t for r in keep) for t in "ABC"},
        "listings": [{f: r.get(f) for f in fields} for r in keep],
    }

    STORE.parent.mkdir(exist_ok=True)
    STORE.write_text(json.dumps(store, separators=(",", ":")))
    CACHE.write_text(json.dumps(cache, indent=0, sort_keys=True))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    print(f"eligible {len(eligible)}, kept {len(keep)} {out['counts']} (scored by {out['scored_by']})")


if __name__ == "__main__":
    main()
