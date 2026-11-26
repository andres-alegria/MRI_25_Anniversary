#!/usr/bin/env python3
"""
Stills of the four summary figures, for the cards that open them (figcards.js).

Each figure is drawn live, alone on a page with the site's palettes, in each
theme, and photographed by headless Chrome:

    figures/stills/<embed>-dark.jpg, figures/stills/<embed>-light.jpg

Needs the site served on http://localhost:8765 (the mri-site preview server)
and Google Chrome. Run it again whenever a figure changes:

    python3 tools/make-figure-stills.py
"""
import importlib.util
import io
import json
import re
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'figures' / 'stills'
PAGE = ROOT / 'tools' / '_figure-still.html'           # written for the capture, removed after
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
SERVER = 'http://localhost:8765'
W, H = 1280, 800                                       # adjust capture size here
QUALITY = 84                                           # adjust JPEG quality here

spec = importlib.util.spec_from_file_location('apply_content', ROOT / 'tools' / 'apply-content.py')
AC = importlib.util.module_from_spec(spec)
spec.loader.exec_module(AC)

STILL = """<!doctype html><html><head><meta charset="utf-8"><base href="../">
<script>document.documentElement.setAttribute('data-theme', new URLSearchParams(location.search).get('theme') || 'dark');</script>
__FONT_LINK__
<style>
__THEMES__
  body { margin: 0; padding: 28px 36px; background: var(--mri-panel); color: var(--mri-text); font-family: Jost, sans-serif; }
</style></head>
<body><div id="h"></div>
<script>document.getElementById('h').setAttribute('data-mri-' + location.hash.slice(1), '');</script>
<script src="embeds.js"></script></body></html>
"""


def main():
    embeds = re.findall(r"embed:\s*'([a-z]+)'", (ROOT / 'figures-data.js').read_text())
    PAGE.write_text(STILL.replace('__FONT_LINK__', AC.FONT_LINK).replace('__THEMES__', AC.theme_css()))
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        for theme in ('dark', 'light'):
            for e in embeds:
                tmp = OUT / f'_{e}-{theme}.png'
                subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars',
                                f'--window-size={W},{H}', '--virtual-time-budget=12000',
                                f'--screenshot={tmp}', f'{SERVER}/tools/{PAGE.name}?theme={theme}#{e}'],
                               check=True, capture_output=True)
                Image.open(tmp).convert('RGB').save(OUT / f'{e}-{theme}.jpg', quality=QUALITY, optimize=True)
                tmp.unlink()
                print(f'figures/stills/{e}-{theme}.jpg')
    finally:
        PAGE.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
