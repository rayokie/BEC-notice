#!/usr/bin/env python3
"""Download the college notice page and save it for the website.

Runs inside GitHub Actions (no server needed). Writes:
  public/data.json   -> {"source", "fetched_at", "bytes", "html"}   (the page's HTML)
  public/status.json -> {"ok", "checked_at", "changed_at", "error", ...}

If the download fails, the previous data.json is left untouched, so the website
keeps showing the last good copy and status.json says what went wrong.
"""
import gzip
import hashlib
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
import zlib
from datetime import datetime, timezone, timedelta
from pathlib import Path

SOURCE = os.environ.get("NOTICE_URL", "https://www.bangabasievening.edu.in/index.php/home/notice")
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "public" / "data.json"
STATUS = ROOT / "public" / "status.json"
STATUS_REFRESH = timedelta(hours=3)  # rewrite status.json at least this often (keeps commits rare)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate",
}

MON = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
DATE_RE = re.compile(r"\b\d{1,2}\s*" + MON + r"\b|\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b", re.I)


def now():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    try:
        return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception:
        return None


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def download(url, verify):
    ctx = ssl.create_default_context() if verify else ssl._create_unverified_context()
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=45, context=ctx) as r:
        raw = r.read()
        enc = (r.headers.get("Content-Encoding") or "").lower()
        charset = r.headers.get_content_charset() or "utf-8"
    if enc == "gzip":
        raw = gzip.decompress(raw)
    elif enc == "deflate":
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
    try:
        return raw.decode(charset, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


def tidy(html):
    """Drop parts the website's parser ignores anyway (smaller file, steadier hash)."""
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    html = re.sub(r"<(script|style|noscript)\b.*?</\1\s*>", "", html, flags=re.S | re.I)
    html = re.sub(r"<input\b[^>]*type=[\"']?hidden[^>]*>", "", html, flags=re.I)
    return html.strip()


def looks_like_notices(html):
    text = re.sub(r"<[^>]+>", " ", html)
    return len(DATE_RE.findall(text)) >= 3


def fetch():
    """Try a few times; last attempts skip certificate checks (some college sites have broken certs)."""
    last = "unknown error"
    for i in range(4):
        verify = i < 2
        if i:
            time.sleep(6 * i)
        try:
            html = download(SOURCE, verify)
            if not looks_like_notices(html):
                last = f"got a page ({len(html)} bytes) but it has no notices in it (blocked / error page?)"
                print(f"attempt {i + 1}: {last}")
                continue
            return tidy(html), (None if verify else "certificate check skipped")
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code} {e.reason}"
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
        print(f"attempt {i + 1} (verify={verify}): {last}")
    raise RuntimeError(last)


def main():
    old_data = read_json(DATA)
    old_status = read_json(STATUS)
    t = now()
    try:
        html, note = fetch()
    except Exception as e:  # noqa: BLE001
        err = str(e)[:300]
        print(f"::warning::Fetch failed: {err}")
        status = {
            "ok": False,
            "checked_at": iso(t),
            "changed_at": old_status.get("changed_at") or old_data.get("fetched_at"),
            "error": err,
            "source": SOURCE,
        }
        if (old_status.get("ok") is not False) or old_status.get("error") != err or _stale(old_status, t):
            write_json(STATUS, status)
        return 0

    digest = hashlib.sha256(html.encode("utf-8")).hexdigest()
    changed = old_data.get("sha256") != digest or not old_data.get("html")
    if changed:
        write_json(DATA, {"source": SOURCE, "fetched_at": iso(t), "bytes": len(html),
                          "sha256": digest, "html": html})
        print(f"Saved new copy ({len(html)} bytes).")
    else:
        print("College page unchanged.")

    status = {
        "ok": True,
        "checked_at": iso(t),
        "changed_at": iso(t) if changed else (old_status.get("changed_at") or old_data.get("fetched_at")),
        "error": None,
        "note": note,
        "bytes": len(html),
        "source": SOURCE,
    }
    if changed or old_status.get("ok") is not True or _stale(old_status, t) or old_status.get("note") != note:
        write_json(STATUS, status)
    return 0


def _stale(old_status, t):
    prev = parse_iso(old_status.get("checked_at") or "")
    return prev is None or t - prev > STATUS_REFRESH


if __name__ == "__main__":
    sys.exit(main())
