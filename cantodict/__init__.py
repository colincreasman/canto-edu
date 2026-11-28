"""Tools for a local, personal-use cache of CantoDict (cantonese.sheik.co.uk).

The site's copyright page allows personal and educational use but forbids
publishing its content, so everything fetched or derived here lives under the
gitignored ``data/cantodict`` directory.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "cantodict"
RAW = DATA / "raw"
BASE = "https://cantonese.sheik.co.uk/"
