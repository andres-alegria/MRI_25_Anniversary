#!/usr/bin/env python3
"""
MRI 25 print edition: the whole web page as an A4 book, laid out by InDesign.

    python3 tools/print/make-print.py            # lays out, saves the .indd and exports the PDF
    python3 tools/print/make-print.py --data     # only writes the content file book.jsx reads
    python3 tools/print/make-print.py --stops 1,2,22   # a trial with those stops, in a temporary folder

What it reads: stories-data.js and figures-data.js (the page's own content), art/stations.json
(the order of the stops), and the print assets in Print_Edition/Links, made beforehand by
    node tools/print/assets.mjs        clips, plates, journey map, logo and the four figures as PDF
    python3 tools/print/photos.py      the photos at the authors' original resolution
What it writes: Print_Edition/MRI25_Print_v<letter>.indd and .pdf, a new letter every run, so a
file someone has started editing is never overwritten.

The layout itself lives in book.jsx, which InDesign runs. Every type decision is a named
paragraph or character style in the document, so the .indd can be restyled by hand.
"""
import html
import json
import os
import re
import string
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent.parent
HERE = Path(__file__).resolve().parent
BOOK = Path(os.path.expanduser('~/Desktop/Chambas/2026_07_MRI_Book'))
OUT = BOOK / 'Print_Edition'
LINKS = OUT / 'Links'
NODE = Path(os.path.expanduser('~/.nvm/versions/node/v24.18.1/bin/node'))
Image.MAX_IMAGE_PIXELS = None

# --- the page's words that live outside the data files (index.html, ascent.js) ---------------
HERO = dict(eyebrow='MRI \u00b7 25th anniversary publication',
            title='Stories from Our Changing Mountains',
            standfirst='Twenty-five stories from a quarter-century of mountain research \u2014 '
                       'an uphill journey from the lowlands to the cryosphere.')
JOURNEY = dict(title='The Mountain Journey',
               sub='Twenty-five stories, from the valley floor to the summit ice.')
ABOUT = ('For 25 years, the Mountain Research Initiative has promoted and coordinated global change '
         'research in mountain regions across borders and disciplines. This anniversary publication '
         'gathers twenty-five stories from the MRI network \u2014 each one possible only because of a '
         'quarter-century of sustained observation, collaboration, and exchange.')
COPYRIGHT = '\u00a9 MRI 2026'
URL = 'www.mountainresearchinitiative.org'

# web-only sentences that make no sense on paper (they ask the reader to hover or click)
WEB_ONLY = re.compile(r'\s*(Hover|Click|Tap)[^.]*\.')

# --- page geometry the image sizes depend on (keep in step with book.jsx) --------------------
TEXT_W = 175.0        # mm: text width, two columns of 85 with a 5 mm gutter
COL_W = 85.0
WIDE_MAX_H = 115.0    # mm: tallest picture across both columns
COL_MAX_H = 110.0     # mm: tallest picture in one column
WIDE_MIN_PX = 1250    # px: narrower originals stay in one column, where they still print sharp

TAG_ORDER = ['Glaciers & Ice', 'Snow & Permafrost', 'Water', 'Climate', 'Hazards', 'Ecosystems',
             'Land Use', 'Livelihoods', 'Culture', 'Governance', 'Equity', 'Knowledge']


# ---------------------------------------------------------------------------------------------
def content():
    js = ('global.window={};const fs=require("fs");'
          'eval(fs.readFileSync("stories-data.js","utf8")+";"+fs.readFileSync("figures-data.js","utf8"));'
          'process.stdout.write(JSON.stringify({s:window.MRI_CONTENT,f:window.MRI_FIGURES}))')
    d = json.loads(subprocess.run([str(NODE), '-e', js], cwd=ROOT, capture_output=True, check=True, text=True).stdout)
    return d['s'], d['f']


class Runs(HTMLParser):
    """Inline HTML to plain text plus [start, end, character style] runs."""
    STYLE = {'em': 'Italic', 'i': 'Italic', 'strong': 'Bold', 'b': 'Bold', 'sup': 'Superscript', 'a': 'Link'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text, self.runs, self.open = '', [], []

    def handle_starttag(self, tag, attrs):
        if tag in self.STYLE:
            self.open.append((self.STYLE[tag], len(self.text)))
        elif tag == 'br':
            self.text += ' '

    def handle_endtag(self, tag):
        name = self.STYLE.get(tag)
        for k in range(len(self.open) - 1, -1, -1):
            if self.open[k][0] == name:
                start = self.open.pop(k)[1]
                if name != 'Link' and len(self.text) > start:
                    self.runs.append([start, len(self.text), name])
                return

    def handle_data(self, d):
        d = re.sub(r'[\r\n\t]+', ' ', d)
        if any(n == 'Link' for n, _ in self.open):           # a URL: a place to break after each / and .
            d = re.sub(r'([/.](?=[^\s/.]))', '\\1\u200b', d)
        self.text += d


def runs(x):
    p = Runs()
    p.feed(x or '')
    p.close()
    t = p.text.replace('\u2028', ' ')
    assert all(ord(c) < 0x10000 for c in t), 'a character outside the BMP: ' + t[:60]
    return t, p.runs


def para(style, x='', **extra):
    t, r = runs(x)
    d = dict(s=style, t=t)
    if r:
        d['r'] = r
    d.update(extra)
    return d


def plain(style, t, **extra):
    d = dict(s=style, t=t)
    d.update(extra)
    return d


# --- pictures ----------------------------------------------------------------------------------
def picture(src):
    """A web image path to its print copy, with its pixel size."""
    name = Path(src).name
    f = LINKS / 'photos' / name
    if not f.exists():
        print('  ! no print copy of', name, '- using the web copy')
        f = ROOT / src
    w, h = Image.open(f).size
    return str(f), w, h


def fit(w, h, wide):
    a = w / h
    if wide:
        W, H = TEXT_W, TEXT_W / a
        if H > WIDE_MAX_H:
            H, W = WIDE_MAX_H, WIDE_MAX_H * a
    else:
        W, H = COL_W, COL_W / a
        if H > COL_MAX_H:
            H, W = COL_MAX_H, COL_MAX_H * a
    return round(W, 2), round(H, 2)


def figure(src, caption, force_wide=None):
    """Landscape pictures and the authors' figures go across both columns; portraits, 4:3 photos and
    small originals stay in one."""
    f, w, h = picture(src)
    numbered = re.match(r'(<[^>]+>)*\s*fig', caption or '', re.I)
    wide = force_wide if force_wide is not None else (
        w >= WIDE_MIN_PX and (w / h >= 1.45 or (numbered and w / h >= 1.2)))
    W, H = fit(w, h, wide)
    out = [plain('Figure wide' if wide else 'Figure', '#', fig=dict(file=f, w=W, h=H, px=[w, h]))]
    if caption:
        out.append(para('Caption wide' if wide else 'Caption', caption))
    return out


def gallery(b):
    """Two pictures a row, each with its own caption, across both columns."""
    cw = TEXT_W / 2
    rows, row = [], []
    for it in b['items']:
        f, w, h = picture(it['src'])
        W = round(cw - 3, 2)
        cell = [plain('Figure', '#', fig=dict(file=f, w=W, h=round(W * h / w, 2), px=[w, h]))]
        if it.get('caption'):
            cell.append(para('Caption', it['caption']))
        row.append(cell)
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row + [[plain('Caption', '')]])
    out = [plain('Figure wide', '#', table=dict(cols=[cw, cw], rows=rows, kind='gallery'))]
    if b.get('caption'):
        out.append(para('Caption wide', b['caption']))
    return out


def zones(b):
    """Kilimanjaro's zones as on the page: name and range beside a band of each zone, the summit first."""
    cols = [27.0, COL_W - 27.0]
    rows = []
    for it in b['items']:
        f, w, h = picture(it['src'])
        W = round(cols[1], 2)
        rows.append([[plain('Zone name', it['name']), plain('Zone range', it['range'])],
                     # adjust: band shape. 4.4:1 in print (3:1 on the page) keeps all seven zones in one column
                     [plain('Figure', '#', fig=dict(file=f, w=W, h=round(W / 4.4, 2), px=[w, h]))]])
    out = [plain('Figure', '#', table=dict(cols=cols, rows=rows, kind='zones'))]
    if b.get('caption'):
        out.append(para('Caption', b['caption']))
    return out


# --- placeholder text for the stories still to come -----------------------------------------
LOREM = ('lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt ut labore et '
         'dolore magna aliqua ut enim ad minim veniam quis nostrud exercitation ullamco laboris nisi ut aliquip '
         'ex ea commodo consequat duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu '
         'fugiat nulla pariatur excepteur sint occaecat cupidatat non proident sunt in culpa qui officia deserunt '
         'mollit anim id est laborum').split()


def lorem(n, k):
    words = [LOREM[(k * 7 + i) % len(LOREM)] for i in range(n)]
    out, cap = [], True
    for i, w in enumerate(words):
        out.append(w.capitalize() if cap else w)
        cap = False
        if (i + 1) % 13 == 0 and i < n - 1:
            out[-1] += '.'
            cap = True
        elif (i + 1) % 7 == 0 and i < n - 1:
            out[-1] += ','
    return ' '.join(out) + '.'


def pending_body(num):
    """About 800 words, two subheadings and one picture to come: close to the length the blueprint asks for."""
    k = num * 3
    b = [plain('Lead', lorem(62, k))]
    for i in range(3):
        b.append(plain('Body', lorem(95, k + i + 1)))
    b.append(plain('Subhead', 'Subheading to come'))
    b.append(plain('Body first', lorem(95, k + 5)))
    b.append(plain('Body', lorem(95, k + 6)))
    b.append(plain('Figure wide', '#', fig=dict(file=None, w=TEXT_W, h=round(TEXT_W * 9 / 16, 2))))
    b.append(plain('Caption wide', 'Picture and caption to come.'))
    b.append(plain('Subhead', 'Subheading to come'))
    for i in range(2):                         # sized so a placeholder story ends on its second page
        b.append(plain('Body first' if i == 0 else 'Body', lorem(95, k + 7 + i)))
    b.append(plain('Refs head', 'References'))
    b.append(plain('Ref plain', 'References to come.'))
    return b


# --- one story ----------------------------------------------------------------------------------
def story(s, stop, total):
    ready = s['status'] == 'draft'
    tags = [t for t in TAG_ORDER if t in (s.get('tags') or [])] if ready else []
    kick = 'Story %d of %d' % (stop, total)
    k = dict(s='Kicker', t=kick)
    if tags:                                   # the themes, each in its own colour
        r, t = [], kick + '\u2003'
        for i, tag in enumerate(tags):
            if i:
                t += '\u2002\u00b7\u2002'
            r.append([len(t), len(t) + len(tag), 'Tag ' + tag])
            t += tag
        k = dict(s='Kicker', t=t, r=r)
    ps = [k]
    if ready:
        ps.append(para('Story title', s['title']))
        by = '; '.join(a['name'] + (', ' + a['institution'] if a.get('institution') else '') for a in s['authors'])
        ps.append(plain('Authors', by))
        ps.append(para('Lead', s['lead']))
        if s.get('image'):
            ps += figure(s['image']['src'], s['image'].get('caption', ''))
        after_break = False
        notes = 0
        for b in s.get('body', []):
            t = b['t']
            if t == 'p':
                ps.append(para('Body first' if after_break else 'Body', b['x']))
                after_break = False
            elif t == 'sub':
                ps.append(para('Subhead', b['x']))
                after_break = True
            elif t == 'quote':
                ps.append(para('Quote', b['x']))
                after_break = True
            elif t == 'note':
                ps.append(para('Note first' if not notes else 'Note', b['x']))
                notes += 1
            elif t == 'fig':
                ps += figure(b['src'], b.get('caption', ''))
            elif t == 'gallery':
                ps += gallery(b)
            elif t == 'zones':
                ps += zones(b)
            else:
                raise SystemExit('story %d: block type %s has no print style' % (s['num'], t))
        if s.get('refs'):
            ps.append(plain('Refs head', 'References'))
            for r in s['refs']:
                t, rr = runs(r['x'])
                pre = '%d.\t' % r['n']
                ps.append(dict(s='Ref', t=pre + t, r=[[a + len(pre), b, c] for a, b, c in rr]) if rr else
                          dict(s='Ref', t=pre + t))
        if s.get('further'):
            ps.append(plain('Refs head', 'Further reading'))
            for r in s['further']:
                ps.append(para('Ref plain', r['x']))
        note = None
    else:
        ps.append(plain('Story title', 'Title to come'))
        ps.append(plain('Authors', 'Author names to come'))
        ps += pending_body(s['num'])
        who = '; '.join(a['name'] for a in s.get('authors') or []) or 'no authors listed yet'
        note = ('Stop %d is still in development (story %d in stories-data.js). Working title: %s. %s. '
                'Everything in this story is placeholder text.' % (stop, s['num'], html.unescape(s['title']), who))
    return dict(stop=stop, story=s['num'], ready=ready, clip=str(LINKS / 'clips' / ('story-%02d.pdf' % s['num'])),
                title=runs(s['title'])[0] if ready else 'Title to come', paras=ps, note=note)


def pdf_size(f):
    out = subprocess.run(['pdfinfo', str(f)], capture_output=True, text=True, check=True).stdout
    w, h = map(float, re.search(r'Page size:\s+([\d.]+) x ([\d.]+)', out).groups())
    return w, h


def build_data():
    C, F = content()
    by = {s['num']: s for s in C['STORIES']}
    stations = json.loads((ROOT / 'art' / 'stations.json').read_text())['stations']
    total = len(stations)
    stories = [story(by[st['story']], st['order'], total) for st in sorted(stations, key=lambda x: x['order'])]

    figs = []
    for f in F['FIGURES']:
        p = LINKS / 'figures' / ('fig-%s.pdf' % f['embed'])
        w, h = pdf_size(p)
        intro = WEB_ONLY.sub('', f.get('intro', '')).strip()
        figs.append(dict(kicker=f['title'], title=f['subtitle'], intro=intro, file=str(p), w=w, h=h,
                         caption=f.get('caption', '')))

    # credits: what the page already knows, and brackets for what MRI still has to supply
    cred = [plain('Credits head', 'Published by'),
            plain('Credits', 'Mountain Research Initiative (MRI), [address to come]'),
            plain('Credits head', 'Editors'),
            plain('Credits', '[Names to come]'),
            plain('Credits head', 'Authors')]
    for st in stories:
        s = by[st['story']]
        if st['ready']:
            names = '; '.join(a['name'] + (' (' + a['institution'] + ')' if a.get('institution') else '')
                              for a in s['authors'])
            cred.append(dict(s='Credits list', t='%d\t%s' % (st['stop'], names)))
        else:
            cred.append(dict(s='Credits list', t='%d\t[to come]' % st['stop']))
    cred += [plain('Credits head', 'Design, illustration and data visualization'),
             plain('Credits', 'Andr\u00e9s Alegr\u00eda, Graphics in Science'),
             plain('Credits head', 'Photographs'),
             plain('Credits', 'Credits for each photograph are given in its caption.'),
             plain('Credits head', 'Data visualizations'),
             plain('Credits', 'The sources are given under each visualization.'),
             plain('Credits head', 'Typefaces'),
             plain('Credits', 'Jost and Source Serif 4, both under the SIL Open Font License.'),
             plain('Credits head', 'Acknowledgements'),
             plain('Credits', '[Acknowledgements to come]'),
             plain('Credits head', 'Suggested citation'),
             plain('Credits', '[Editors] (2026). ' + HERO['title'] + '. Mountain Research Initiative, [place]. '
                   'DOI: [to come]'),
             plain('Credits head', 'Licence'),
             plain('Credits', '[To be confirmed]'),
             plain('Credits', '\u00a9 Mountain Research Initiative 2026')]

    preamble = [plain('Preamble head', 'Preamble'),
                plain('Preamble', lorem(95, 1)),
                plain('Preamble', lorem(80, 2)),
                plain('Signature', '[Name], [role], Mountain Research Initiative')]

    letter = next(c for c in string.ascii_lowercase
                  if not (OUT / ('MRI25_Print_v%s.indd' % c)).exists())
    return dict(
        hero=HERO, journey=JOURNEY, about=ABOUT, copyright=COPYRIGHT, url=URL,
        figures=dict(eyebrow=F['FIGURES_EYEBROW'], heading=F['FIGURES_HEADING'],
                     standfirst=F['FIGURES_STANDFIRST'], items=figs),
        tags={t: c for t, c in TAGS.items()},
        stories=stories, credits=cred, preamble=preamble,
        art=dict(cover=str(LINKS / 'art' / 'plate-dark.pdf'), journey=str(LINKS / 'art' / 'journey-map.pdf'),
                 logo_white=str(LINKS / 'art' / 'mri-25-logo-white.pdf'),
                 logo_blue=str(LINKS / 'art' / 'mri-25-logo-blue.pdf')),
        out=dict(indd=str(OUT / ('MRI25_Print_v%s.indd' % letter)), pdf=str(OUT / ('MRI25_Print_v%s.pdf' % letter)),
                 log=str(Path(tempfile.gettempdir()) / 'mri25-print.log')))


# The theme colours of the light page (tools/apply-content.py, TAG_TOKENS), as RGB for the swatches
TAGS = {
    'Glaciers & Ice': '#517686', 'Snow & Permafrost': '#5e7581', 'Water': '#33698f', 'Climate': '#b05837',
    'Hazards': '#a8453e', 'Ecosystems': '#567c46', 'Land Use': '#7d6b45', 'Livelihoods': '#896c30',
    'Culture': '#7a6a94', 'Governance': '#55707d', 'Equity': '#9c4f6d', 'Knowledge': '#647756',
}


def main():
    data = build_data()
    tmp = Path(tempfile.mkdtemp(prefix='mri25-print-'))
    if '--stops' in sys.argv:                  # a trial on a few stories, written to a temporary folder
        keep = {int(x) for x in sys.argv[sys.argv.index('--stops') + 1].split(',')}
        data['stories'] = [s for s in data['stories'] if s['stop'] in keep]
        data['out'] = dict(indd=str(tmp / 'trial.indd'), pdf=str(tmp / 'trial.pdf'), log=str(tmp / 'trial.log'))
    (tmp / 'book-data.jsx').write_text('var DATA = ' + json.dumps(data, ensure_ascii=True) + ';\n')
    print('content:', tmp / 'book-data.jsx')
    print('stories:', sum(s['ready'] for s in data['stories']), 'finished,',
          sum(not s['ready'] for s in data['stories']), 'placeholders')
    if '--data' in sys.argv:
        return
    run = tmp / 'run.jsx'
    run.write_text('var DATA_FILE = %s;\n$.evalFile(File(%s));\n' % (
        json.dumps(str(tmp / 'book-data.jsx')), json.dumps(str(HERE / 'book.jsx'))))
    print('InDesign is laying out', data['out']['indd'], '...')
    r = subprocess.run(['osascript', '-e', 'with timeout of 3600 seconds',
                        '-e', 'tell application id "com.adobe.indesign" to do script (POSIX file "%s") '
                              'language javascript' % run, '-e', 'end timeout'],
                       capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    if r.returncode:                           # InDesign gave no answer: show how far the log got
        log = Path(data['out']['log'])
        print('--- log so far (%s) ---' % log)
        print(log.read_text() if log.exists() else '(no log)')


if __name__ == '__main__':
    main()
