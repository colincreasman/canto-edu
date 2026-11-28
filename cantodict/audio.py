"""Fetch native-speaker MP3s for the few CantoDict examples a book uses.

Personal use only: files are cached in the gitignored data/cantodict/audio/
and fetched one at a time, once, with the crawler's delay and user agent.
"""

import time
import urllib.request

from . import DATA
from .crawl import USER_AGENT
from .examples import examples

AUDIO = DATA / "audio"


def ensure(ids, delay=1.0):
    """Return {example_id: Path} for every requested example that has audio."""
    AUDIO.mkdir(parents=True, exist_ok=True)
    rows = examples()
    found = {}
    for example_id in ids:
        row = rows.get(example_id)
        if not row or not row.get("audio"):
            continue
        path = AUDIO / f"example{example_id}.mp3"
        if not path.exists() or path.stat().st_size == 0:
            url = row["audio"].replace("http://www.", "https://").replace("http://", "https://")
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            try:
                with urllib.request.urlopen(request, timeout=45) as response:
                    body = response.read()
            except OSError as error:
                print(f"  ! audio {example_id}: {error}")
                continue
            if body[:3] == b"ID3" or body[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
                path.write_bytes(body)
            time.sleep(delay)
        if path.exists():
            found[example_id] = path
    return found


if __name__ == "__main__":
    import sys

    print(ensure([int(arg) for arg in sys.argv[1:]]))
