#!/usr/bin/env python3
"""The story clips as WebP, for the page.

The clips are drawn as SVG (tools/range3d) and stay in art/clips as the
source. As SVG each one is 1.7-4.6 MB of paths, about 1 MB on the wire; the
page shows it at most some 920 px wide. This renders each clip once with
Chrome, at twice that width, and stores the picture next to its source:

    art/clips/story-NN-theme.svg   ->   art/clips/story-NN-theme.webp

The page asks for the .webp (clipSrc in ascent.js). Run this again after any
clip is redrawn. It notes which drawing each picture was made from in
art/clips/webp-made-from.json, and tools/apply-content.py stops the build
when a drawing has changed since, so the page cannot keep an old picture
unnoticed.

    python3 tools/make-clip-webp.py            every clip, both themes
    python3 tools/make-clip-webp.py 3 21       only stories 3 and 21
"""
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLIPS = ROOT / 'art' / 'clips'
MADE_FROM = CLIPS / 'webp-made-from.json'      # drawing -> its sha1 when the picture was made
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

WIDTH = 1800                    # the picture's width, px: twice the widest the page shows a clip — adjust here
QUALITY = 86                    # WebP quality, 0-100: higher is cleaner and heavier — adjust here
EFFORT = 6                      # how hard the encoder works, 0-6: only the time it takes changes


def size_of(svg: pathlib.Path):
    """The clip's own width and height, from its viewBox."""
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg.read_text()[:600])
    if not m:
        sys.exit('%s: no viewBox to size the picture by' % svg.name)
    return float(m.group(1)), float(m.group(2))


def render(svg: pathlib.Path, png: pathlib.Path, w: int, h: int, work: pathlib.Path) -> None:
    """One screenshot of the clip, shown the way the page shows it: as an image, w px wide."""
    page = work / 'page.html'
    page.write_text('<!doctype html><meta charset="utf-8"><style>html,body{margin:0}img{display:block}</style>'
                    '<img src="%s" width="%d" height="%d">' % (svg.as_uri(), w, h))
    # No --disable-gpu: Chrome's software drawing smooths the fine lines differently from what a
    # reader's browser draws out of the SVG, and the picture should be that drawing, not another one.
    # Chrome writes the file and does not always leave by itself: wait for the file, then stop it.
    chrome = subprocess.Popen([CHROME, '--headless=new', '--hide-scrollbars', '--no-first-run',
                               '--force-color-profile=srgb', '--force-device-scale-factor=1',
                               '--allow-file-access-from-files', '--user-data-dir=%s' % (work / 'profile'),
                               '--window-size=%d,%d' % (w, h), '--screenshot=%s' % png, page.as_uri()],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(240):                              # up to a minute
            if chrome.poll() is not None:
                break
            if png.exists() and png.stat().st_size > 0:
                time.sleep(0.4)
                break
            time.sleep(0.25)
    finally:
        if chrome.poll() is None:
            chrome.terminate()
            try:
                chrome.wait(timeout=5)
            except subprocess.TimeoutExpired:
                chrome.kill()
    if not png.exists():
        sys.exit('%s: Chrome wrote no picture' % svg.name)


def convert(svg: pathlib.Path) -> pathlib.Path:
    sw, sh = size_of(svg)
    w, h = WIDTH, round(WIDTH * sh / sw)
    work = pathlib.Path(tempfile.mkdtemp(prefix='clip-webp-'))
    try:
        png = work / 'clip.png'
        render(svg, png, w, h, work)
        im = Image.open(png).convert('RGB')
        if im.size != (w, h):
            sys.exit('%s: rendered at %dx%d, expected %dx%d' % (svg.name, im.size[0], im.size[1], w, h))
        out = svg.with_suffix('.webp')
        im.save(out, 'WEBP', quality=QUALITY, method=EFFORT)
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == '__main__':
    args = sys.argv[1:]
    only = {'%02d' % int(a) for a in args}
    todo = [s for s in sorted(CLIPS.glob('story-*.svg')) if not only or s.name[6:8] in only]
    if not todo:
        sys.exit('no clips found in %s' % CLIPS)
    made = json.loads(MADE_FROM.read_text()) if MADE_FROM.exists() else {}
    total = 0
    for s in todo:
        out = convert(s)
        made[s.name] = hashlib.sha1(s.read_bytes()).hexdigest()
        total += out.stat().st_size
        print('wrote %s  %d KB' % (out.name, round(out.stat().st_size / 1024)), flush=True)
    made = {k: v for k, v in made.items() if (CLIPS / k).exists()}        # a clip that is gone leaves the record
    MADE_FROM.write_text(json.dumps(made, indent=1, sort_keys=True) + '\n')
    print('%d pictures, %.1f MB together' % (len(todo), total / 1e6))
