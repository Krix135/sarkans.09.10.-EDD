#!/usr/bin/env python3
"""Download the flags of countries that no longer exist (public domain, Wikimedia Commons) for
make_gone_country_quiz.py. They go into old_flags/ (not committed); the simple ones are drawn by the quiz
script itself.

    python3 fetch_old_flags.py

One request at a time, with backoff, because Commons rate-limits.
Needs network access to upload.wikimedia.org, and cairosvg to render the SVGs.
"""

import hashlib
import os
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "old_flags")
UA = "FunnyQuizzShortsGenerator/1.0 (educational quiz video generator)"
FLAGS = {   # code: Commons file name (all public domain)
    "SU": "Flag_of_the_Soviet_Union.svg",
    "DD": "Flag_of_East_Germany.svg",
    "ZR": "Flag_of_Zaire.svg",
    "BU": "Flag_of_Myanmar_(1974–2010).svg",
    "CD": "Flag_of_the_Democratic_Republic_of_the_Congo.svg",
}


def url_for(name):
    h = hashlib.md5(name.encode()).hexdigest()
    return f"https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(name)}"


def get(url, tries=8):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            wait = 45 * 2 ** min(k, 4)
            print(f"  {url}: {e}; retry in {wait}s", flush=True)
            time.sleep(wait)
    raise RuntimeError(url)


def main():
    import cairosvg
    os.makedirs(OUT, exist_ok=True)
    for code, name in FLAGS.items():
        path = os.path.join(OUT, code + ".png")
        if os.path.exists(path) and os.path.getsize(path) > 0:
            continue
        svg = get(url_for(name))
        cairosvg.svg2png(bytestring=svg, write_to=path, output_width=1200)
        print(f"{code}: {name}", flush=True)
        time.sleep(20)


if __name__ == "__main__":
    main()
