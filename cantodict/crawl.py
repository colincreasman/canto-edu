"""Polite, resumable crawler for a personal CantoDict cache.

One request at a time, a fixed delay between requests, an honest user agent
and a disk cache, so re-runs only fetch what is missing.

    python -m cantodict.crawl --phase static
    python -m cantodict.crawl --phase examples chars words-core
    python -m cantodict.crawl --phase words-all      # ~3,000 list pages
"""

import argparse
import hashlib
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from datetime import datetime, timezone

from . import BASE, RAW

USER_AGENT = (
    "canto-edu personal study crawler "
    "(+https://github.com/colincreasman/canto-edu; one request at a time)"
)
INDEX = RAW / "index.jsonl"
HOSTS = {"cantonese.sheik.co.uk", "www.cantonese.sheik.co.uk"}
STATIC_SEEDS = (
    "", "essays/index.htm", "intindex.htm", "justforfun.htm", "absbeginners.htm",
    "words/index.htm", "tests/index.htm", "help.htm", "faq.htm", "about.htm",
    "featured_threads.htm", "hong_kong/mtr.htm", "copyright.htm",
)
STATIC_EXCLUDE = re.compile(
    r"^/(phorum|scripts|dictionary|shop|chat|images|audio|flashcards|games|"
    r"notepads|cgi-bin|forum)\b|\.(php|mp3|wav|gif|jpe?g|png|pdf|zip|exe|swf|css|js)$"
    r"|^/(donate|contact|commercial_links|helpthissite)\.htm$",
    re.I,
)
STATIC_ALLOW_DIRS = re.compile(
    r"^/([a-z0-9_\-]+\.html?|essays/[^/]+|hong_kong/[^/]+|words/[^/]+|tests/[^/]*\.htm|"
    r"experiences/[^/]+|riddles/[^/]*|poems/[^/]*|songs/[^/]*|humour/[^/]*|)$",
    re.I,
)


class Fetcher:
    def __init__(self, delay):
        self.delay = delay
        self.last = 0.0
        RAW.mkdir(parents=True, exist_ok=True)
        self.index = {}
        if INDEX.exists():
            for line in INDEX.read_text().splitlines():
                if line.strip():
                    entry = json.loads(line)
                    self.index[entry["url"]] = entry
        self.fetched = 0

    @staticmethod
    def cache_name(url):
        return hashlib.sha1(url.encode()).hexdigest() + ".html"

    def cached(self, url):
        entry = self.index.get(url)
        if entry is not None and entry.get("status") != 200:
            return None
        path = RAW / self.cache_name(url)
        return path.read_bytes() if path.exists() else None

    def get(self, url, *, refresh=False):
        if not refresh:
            body = self.cached(url)
            if body is not None:
                return body
        for attempt in range(4):
            wait = self.last + self.delay - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self.last = time.monotonic()
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            try:
                with urllib.request.urlopen(request, timeout=45) as response:
                    body = response.read()
                    status = response.status
            except urllib.error.HTTPError as error:
                status, body = error.code, b""
                if status in (429, 500, 502, 503, 504):
                    retry = error.headers.get("Retry-After")
                    time.sleep(int(retry) if retry and retry.isdigit() else 15 * (attempt + 1))
                    continue
            except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
                print(f"  ! {url}: {error}; retrying", file=sys.stderr)
                time.sleep(10 * (attempt + 1))
                continue
            self.record(url, status, body)
            return body if status == 200 else None
        self.record(url, -1, b"")
        return None

    def record(self, url, status, body):
        name = self.cache_name(url)
        if status == 200:
            (RAW / name).write_bytes(body)
        entry = {
            "url": url, "file": name, "status": status, "bytes": len(body),
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        self.index[url] = entry
        with INDEX.open("a") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.fetched += 1
        if self.fetched % 25 == 0:
            print(f"  fetched {self.fetched} (last: {url})", flush=True)


def decode(body):
    match = re.search(rb'charset=["\']?([a-zA-Z0-9_\-]+)', body[:4000])
    charset = match.group(1).decode() if match else "utf-8"
    try:
        return body.decode(charset, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


def normalise(base_url, href):
    href = href.strip()
    if not href or href.startswith(("javascript:", "mailto:", "#")):
        return None
    url = urllib.parse.urljoin(base_url, href)
    parts = urllib.parse.urlsplit(url)
    if parts.hostname not in HOSTS:
        return None
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    return urllib.parse.urlunsplit(("https", "cantonese.sheik.co.uk", path, parts.query, ""))


def crawl_static(fetcher, limit):
    queue = deque((BASE + seed, 0) for seed in STATIC_SEEDS)
    seen = set()
    count = 0
    while queue and count < limit:
        url, depth = queue.popleft()
        if url in seen:
            continue
        seen.add(url)
        body = fetcher.get(url)
        count += 1
        if body is None or depth >= 3:
            continue
        for href in re.findall(rb'href\s*=\s*["\']([^"\']+)["\']', body, re.I):
            target = normalise(url, href.decode("latin-1"))
            if not target or target in seen:
                continue
            parts = urllib.parse.urlsplit(target)
            if parts.query or STATIC_EXCLUDE.search(parts.path):
                continue
            if not STATIC_ALLOW_DIRS.match(parts.path):
                continue
            queue.append((target, depth + 1))
    print(f"static: {count} pages visited")


def total_from(body, pattern):
    match = re.search(pattern, decode(body))
    return int(match.group(1)) if match else 0


def crawl_examples(fetcher):
    template = BASE + "scripts/examplelist.htm?action=&wordtype=0&level=-1&page={page}&filter_by_audio=0"
    first = fetcher.get(template.format(page=0))
    total = total_from(first, r"Showing \d+-\d+ of (\d+)")
    pages = math.ceil(total / 10)
    for page in range(1, pages):
        fetcher.get(template.format(page=page))
    print(f"examples: {total} sentences across {pages} pages")


def crawl_chars(fetcher):
    template = BASE + "scripts/masterlist.htm?action=onelevel&level={level}&page={page}"
    for level in (1, 2, 3, 4):
        first = fetcher.get(template.format(level=level, page=0))
        total = total_from(first, r"Showing \d+-\d+ of (\d+)")
        pages = math.ceil(total / 50)
        for page in range(1, pages):
            fetcher.get(template.format(level=level, page=page))
        print(f"characters level {level}: {total} across {pages} pages")


def crawl_words(fetcher, levels):
    template = BASE + "scripts/wordlist.htm?action=&wordtype=0&level={level}&page={page}"
    for level in levels:
        first = fetcher.get(template.format(level=level, page=0))
        total = total_from(first, r"Showing \d+-\d+ of (\d+)")
        pages = math.ceil(total / 20)
        for page in range(1, pages):
            fetcher.get(template.format(level=level, page=page))
        print(f"words level {level}: {total} across {pages} pages", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--phase", nargs="+", default=["static", "examples", "chars", "words-core"],
        choices=["static", "examples", "chars", "words-core", "words-all"],
    )
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between requests")
    parser.add_argument("--static-limit", type=int, default=700)
    args = parser.parse_args()
    fetcher = Fetcher(args.delay)
    for phase in args.phase:
        print(f"== {phase}", flush=True)
        if phase == "static":
            crawl_static(fetcher, args.static_limit)
        elif phase == "examples":
            crawl_examples(fetcher)
        elif phase == "chars":
            crawl_chars(fetcher)
        elif phase == "words-core":
            crawl_words(fetcher, (1, 2))
        elif phase == "words-all":
            crawl_words(fetcher, (1, 2, 5, 4, 3))
    print(f"done: {fetcher.fetched} new requests", flush=True)


if __name__ == "__main__":
    main()
