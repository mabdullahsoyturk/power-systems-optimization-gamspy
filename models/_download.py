"""Electricity prices of Austin.

They are data of the grid operator ERCOT without an open licence, so they are not part of this repository. They are
downloaded on first use from the repository of the course, checked against a hash and kept in data/cache.
"""

import hashlib
import os
import tempfile
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
COURSE = (
    "https://raw.githubusercontent.com/Power-Systems-Optimization-Course/power-systems-optimization/"
    "1edccc0304c9e3414abc48345b691171e6b5d046"
)
FILES = {
    "Austin_Prices.csv": (
        "Homeworks/HW6/Austin_Prices.csv",
        "c73351c2c6541b67dbdaafd2f0b94eadfe7e742fcc9a6c08c8cfab82f9a98eda",
    ),
}


def fetch(name: str) -> Path:
    path, digest = FILES[name]
    url = f"{COURSE}/{path}"
    target = DATA / "cache" / name
    if not target.exists():
        with urllib.request.urlopen(url, timeout=120) as response:
            content = response.read()
        if hashlib.sha256(content).hexdigest() != digest:
            raise RuntimeError(f"{url} has changed since the reference values were recorded")
        target.parent.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as file:
            file.write(content)
        os.replace(file.name, target)  # atomic, because several tests may download at the same time
    return target
