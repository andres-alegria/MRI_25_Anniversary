#!/usr/bin/env python3
"""A link of its own for every finished story.

    stories/<slug>/index.html     what a shared link opens
    stories/<slug>/preview.jpg    the picture a network shows with it

A link to a place inside the page (index.html#...) is one address to LinkedIn,
Facebook or WhatsApp: they drop everything after the #, so all 25 stories would
share one title and one picture. So each story gets a small page that carries
its title, its first sentence and its picture for them, and sends a reader on
to the story in the journey (fromHash() in ascent.js). Anything MRI adds to a
link to count its visits (?utm_source=...) travels along.

The titles, authors, slugs and texts come from stories-data.js. A story gets
its page as soon as its status there is 'draft', and the build stops if it has
no slug. tools/rebuild.sh runs this; by hand:

    python3 tools/make-story-pages.py            the pages, and any picture whose clip changed
    python3 tools/make-story-pages.py --images   every picture again (after changing its look below)
"""
import base64
import hashlib
import html
import importlib.util
import re
import shutil
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'stories'

# ---------------------------------------------------------------------------
# The two things to set when the publication goes live
# ---------------------------------------------------------------------------
# The publication's full address, with the slash at the end. The networks need
# it whole to find the picture; the links themselves work at any address.
BASE = 'https://andres-alegria.github.io/MRI_25_Anniversary/'
# False keeps the pages out of search engines, like index.html before the launch.
SEARCHABLE = False

SITE = 'Stories from Our Changing Mountains'               # adjust the publication's name here
OWNER = 'Mountain Research Initiative'

# ---------------------------------------------------------------------------
# The picture: the story's clip with MRI's logo in the corner. No title in it:
# every network prints the title beside it, and WhatsApp crops to the middle.
# ---------------------------------------------------------------------------
SIZE = (1200, 630)                                         # what the networks ask for, px
THEME = 'dark'                                             # 'dark' or 'light': which of the two clips
CLIP_W = 1060                                              # the clip's width in the picture, px — adjust its size here
CLIP_AT = (70, -72)                                        # its top left corner — adjust its place here
LOGO_W = 150                                               # the logo's width, px — adjust here
LOGO_AT = (44, 462)                                        # its top left corner: at the bottom left the block never reaches it
QUALITY = 88                                               # JPEG quality


def tool(name):
    """Another script of this folder, as a module (their names have dashes)."""
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), ROOT / 'tools' / (name + '.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def finished():
    """The finished stories of stories-data.js."""
    src = (ROOT / 'stories-data.js').read_text()
    start = src.index('const STORIES = [') + len('const STORIES = [')

    def text(obj, key):
        m = re.search(r"\b%s:\s*'((?:[^'\\]|\\.)*)'" % key, obj)
        return re.sub(r'\\(.)', r'\1', m.group(1)) if m else ''

    out = []
    for a, b in tool('import-stories').objects(src, start):
        obj = src[a:b]
        if text(obj, 'status') != 'draft':
            continue
        head = obj[:obj.index("status: 'draft'")]          # before the story's text, where the same words could turn up
        s = dict(num=int(re.search(r'\bnum:\s*(\d+)', head).group(1)), title=text(head, 'title'),
                 slug=text(head, 'slug'), share=text(head, 'share') or first_sentence(text(obj, 'lead')),
                 authors=re.findall(r"\{ name: '((?:[^'\\]|\\.)*)'", head))
        if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', s['slug']):
            sys.exit("story %d (%s) is finished and needs a slug in stories-data.js: small letters, digits and dashes"
                     % (s['num'], s['title']))
        out.append(s)
    slugs = [s['slug'] for s in out]
    if len(set(slugs)) != len(slugs):
        sys.exit('two stories have the same slug in stories-data.js')
    return out


def first_sentence(lead):
    plain = html.unescape(re.sub(r'<[^>]+>', '', re.sub(r'<sup>.*?</sup>', '', lead)))
    return re.match(r'.+?[.!?](?=\s+[^a-z\s]|$)|.+', plain).group(0)


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | {site}</title>
{robots}<meta name="description" content="{text}">
<meta name="author" content="{authors}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="{owner}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{text}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{url}preview.jpg">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="{w}">
<meta property="og:image:height" content="{h}">
<meta property="og:image:alt" content="{alt}">
<meta name="twitter:card" content="summary_large_image">
<!-- made by tools/make-story-pages.py: edit it there. This page is for the networks' previews; a reader goes straight on to the story -->
<script>location.replace('../../' + location.search + '#{slug}');</script>
<style>
  /* seen only where scripts are off: adjust its colours and type here */
  :root {{ color-scheme: dark light; }}
  body {{ margin: 0; background: #0a2238; color: #f2f6f9; font: 400 18px/1.6 'Century Gothic', system-ui, sans-serif; }}
  main {{ max-width: 34em; margin: 0 auto; padding: 12vh 24px; }}
  h1 {{ margin: 0 0 8px; font-size: 32px; line-height: 1.2; }}
  a {{ color: #7cc0f0; }}
  @media (prefers-color-scheme: light) {{ body {{ background: #fff; color: #12283a; }} a {{ color: #0067b2; }} }}
</style>
</head>
<body>
<main>
<h1>{title}</h1>
<p>{authors}</p>
<p>{text}</p>
<p><a href="../../#{slug}">Read the story in {site}</a></p>
</main>
</body>
</html>
"""


def page(s):
    e = lambda t: html.escape(t, quote=True)
    return PAGE.format(
        title=e(s['title']), text=e(s['share']), authors=e(', '.join(s['authors'])), slug=s['slug'],
        url=e(BASE + 'stories/' + s['slug'] + '/'), site=e(SITE), owner=e(OWNER), w=SIZE[0], h=SIZE[1],
        alt=e('Illustration for the story: a block of mountain landscape cut out of the range, with the Mountain Research Initiative’s 25-year logo.'),
        robots='' if SEARCHABLE else '<meta name="robots" content="noindex, nofollow">\n')


def picture(s, out, again):
    """The preview picture, drawn when it is missing or its clip has changed. True when it was."""
    clip = ROOT / 'art' / 'clips' / ('story-%02d-%s.webp' % (s['num'], THEME))
    logo = ROOT / 'images' / ('mri-25-logo-%s.svg' % ('white' if THEME == 'dark' else 'blue'))
    made_from = '%s %s' % (clip.name, hashlib.sha1(clip.read_bytes() + logo.read_bytes()).hexdigest()[:12])
    if out.exists() and not again and Image.open(out).info.get('comment', b'').decode('latin-1') == made_from:
        return False
    W, H = SIZE
    with Image.open(clip) as im:
        ch = round(CLIP_W * im.height / im.width)
        sky = im.convert('RGB').crop((0, 0, 1, im.height))  # the clip's plain sky, a column of it, carried on to both sides
        tmp = Path(tempfile.mkdtemp(prefix='story-page-'))
        sky.save(tmp / 'sky.png')
    data = lambda p, kind: 'data:image/%s;base64,%s' % (kind, base64.b64encode(p.read_bytes()).decode())
    box = re.search(r'viewBox="[\d.]+ [\d.]+ ([\d.]+) ([\d.]+)"', logo.read_text())
    lh = LOGO_W * float(box.group(2)) / float(box.group(1))
    drawing = tmp / 'picture.svg'
    drawing.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">'
        f'<image href="{data(tmp / "sky.png", "png")}" x="0" y="{CLIP_AT[1]}" width="{W}" height="{ch}" preserveAspectRatio="none"/>'
        f'<image href="{data(clip, "webp")}" x="{CLIP_AT[0]}" y="{CLIP_AT[1]}" width="{CLIP_W}" height="{ch}"/>'
        f'<image href="{data(logo, "svg+xml")}" x="{LOGO_AT[0]}" y="{LOGO_AT[1]}" width="{LOGO_W}" height="{lh:.1f}"/>'
        '</svg>')
    try:
        shot = tmp / 'picture.png'
        tool('make-clip-webp').render(drawing, shot, W, H, tmp)
        im = Image.open(shot).convert('RGB')
        if im.size != SIZE:
            sys.exit('%s: drawn at %dx%d, expected %dx%d' % ((out,) + im.size + SIZE))
        im.save(out, 'JPEG', quality=QUALITY, optimize=True, progressive=True, comment=made_from.encode())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return True


def main():
    again = '--images' in sys.argv[1:]
    todo = finished()
    drawn = 0
    for s in todo:
        d = OUT / s['slug']
        d.mkdir(parents=True, exist_ok=True)
        (d / 'index.html').write_text(page(s))
        drawn += picture(s, d / 'preview.jpg', again)
    print('%d story pages in stories/, %d preview pictures drawn. Their address: %s' % (len(todo), drawn, BASE))
    # a link that has been shared must go on working, so a page is never deleted here
    for d in sorted(p.name for p in OUT.iterdir() if p.is_dir()):
        if d not in {s['slug'] for s in todo}:
            print('  note: stories/%s belongs to no finished story. If its link was never shared, delete the folder.' % d)


if __name__ == '__main__':
    main()
