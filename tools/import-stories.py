#!/usr/bin/env python3
"""
Bring the locked story drafts into the site.

Reads each story's final .docx from the MRI book's Stories folder and rewrites
that story's entry in stories-data.js: title, authors, the opening paragraph as
the lead, the body (paragraphs, the drafts' bold subheadings, figures, notes)
and the numbered reference list. The topic, label and tags already on the
entry are kept, and so are its link's name and share line (slug, share). Citations stay exactly as the authors numbered them; the
Unicode superscript digits some drafts use become <sup> like the rest.

The photographs are cropped where the layout needs it, resized for the reader
and saved into images/ without their camera metadata (GPS included).

    python3 tools/import-stories.py              # all stories below
    python3 tools/import-stories.py 5 21         # just these

The numbers here are the stories' own (`num` in stories-data.js). The folders
and the Word files carry the stop's number on the journey instead (since
2 Dec 2026), so each folder is found by its name, never by its number.

Re-running overwrites the generated entries, so edit the drafts or the
STORIES table here rather than the entries in stories-data.js.
"""
import html
import io
import os
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image, ImageCms, ImageOps

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'stories-data.js'
IMAGES = ROOT / 'images'
BOOK = Path(os.path.expanduser('~/Desktop/Chambas/2026_07_MRI_Book/Stories'))
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'

FULL = 1600          # px: longest side of a photo shown at the reader's full width
HALF = 1000          # px: longest side of a photo shown in a two-up gallery
QUALITY = 82         # JPEG quality


# ---------------------------------------------------------------------------
# What each story needs beyond its text. `start` is the first paragraph of the
# story proper (after the title, the bylines and the affiliations); figures sit
# after the paragraph whose text starts with `after`.
# ---------------------------------------------------------------------------
STORIES = {
    2: dict(
        folder='Mountain Observation Systems', start=2,
        authors=[('Maria Shahgedanova', 'University of Reading')],
        figures=[dict(
            after='The Central Asia Mountain Observatory Network', kind='gallery',
            caption='Stations of the Central Asia Mountain Observatory Network (CAMON). Photos: Maria Shahgedanova.',
            items=[
                dict(src='Chon Kyzyl Suu KG CAMON_Shahgedanova.jpg', out='story-02-chon-kyzyl-suu.jpg',
                     aspect=(3, 2), caption='Chon Kyzyl Suu, Kyrgyzstan',
                     alt='A fenced weather station on a mountain meadow, with forested slopes and peaks behind.'),
                dict(src='Mynzhylki KZ CAMON Shahgedanova.JPG', out='story-02-mynzhylki.jpg',
                     aspect=(3, 2), caption='Mynzhylki, Kazakhstan',
                     alt='Weather instruments and masts on a grassy high-mountain slope.'),
                dict(src='Tuyuksu KZ CAMON Shahgedanova.JPG', out='story-02-tuyuksu.jpg',
                     aspect=(3, 2), caption='Tuyuksu, Kazakhstan',
                     alt='An automatic weather station with a solar panel on rocky ground below bare peaks.'),
                dict(src='Ulken Almaty Tuyuksu Observatory KZ CAMON Shahgedanova.JPG', out='story-02-ulken-almaty.jpg',
                     aspect=(3, 2), caption='Ulken Almaty, Tuyuksu Observatory, Kazakhstan',
                     alt='Two people on a gauging platform over a fast mountain stream.'),
            ])],
    ),
    3: dict(
        folder='Elevation Dependent Climate Change', start=2,
        authors=[('Nick Pepin', 'University of Portsmouth')],
        # The author's brief: one photo per zone, stacked as on the mountain (ice at the top),
        # each labelled with its name and approximate elevation range. The ranges are those of
        # the authors' StoryMap "The Melting Snows of Kilimanjaro"; the photos come from its
        # zone folders. Labels are page text, so they stay legible at phone width.
        figures=[dict(
            marker='[Figure: Ecological Zone Mosaic]', kind='zones',
            caption='Kilimanjaro’s ecological zones, from the summit ice fields down to the savannah, '
                    'with their approximate elevation ranges.',
            items=[  # folder, photo, name, range, vertical crop centre (0 top, 1 bottom)
                ('Zone1_IceField', '3_0714S_ 37.3518E.JPG', 'Ice field', 'above 5,600 m', 0.11),
                ('Zone2_Desert', '3_0822S_37_4001E_20221106_1207.jpg', 'Alpine desert', '4,500–5,600 m', 0.55),
                ('Zone3_Moorland', '3_0697S_37_2889E_20221103_1224.jpg', 'Moorland', '3,800–4,500 m', 0.55),
                ('Zone4_GiantHeather', '3_0855S_37_2774E_20221103_0928.jpg', 'Giant heather', '3,000–3,800 m', 0.55),
                ('Zone5_Rainforest', '3_1844S_37_3562E_20221107_1027.jpg', 'Rainforest', '1,800–3,000 m', 0.55),
                ('Zone6_Homegardens', '3_2430S_37_5100E_20221101_1611.jpg', 'Homegardens', '1,200–1,800 m', 0.55),
                ('Zone7_Savannah', '3_3254S_37_2618E_20221108_1616.jpg', 'Savannah', 'below 1,200 m', 0.55),
            ])],
    ),
    4: dict(
        folder='Social Dimensions of Glacier Loss', start=3,
        authors=[('Sofia Lana', 'University of California San Diego'),
                 ('Ignacio Palomo', 'Université Grenoble Alpes')],
        image=dict(src='Planchón Peteroa Complex, Campo Potreros de Cordillera (Lana 2022).jpg',
                   out='story-04-planchon-peteroa.jpg',
                   caption='Planchón Peteroa Complex, Campo Potreros de Cordillera (Lana 2022).',
                   alt='A broad green high-mountain wetland below snow-capped volcanic peaks.'),
        footnotes=True, mark='a',                 # the draft's "a" becomes the asterisk the other stories use
    ),
    5: dict(
        folder='Mountain Water Towers', start=7,
        authors=[('Mark Carey', 'University of Oregon'),
                 ('Holly Moulton', 'College of the Holy Cross'),
                 ('Inés Yanac León', 'Independent scholar, Huaraz, Peru'),
                 ('Heidi Thalman', 'University of Oregon')],
        figures=[
            dict(after='In the upper areas of the glacier-fed Santa River watershed', kind='fig',
                 src='Huerta 4.jpeg', out='story-05-huerta.jpg',
                 caption='Image of a huerta near Peru’s Cordillera Blanca mountains. Photo by Inés Yanac León.',
                 alt='A woman tends a leafy household garden on a slope, with houses and trees behind.'),
            dict(after='Farther downstream on Peru’s desert coast', kind='fig',
                 src='ChavimochicIrrigationAgriculture.JPG', out='story-05-chavimochic.jpg',
                 caption='Image of irrigated agriculture in the desert area of Peru’s coastal Chavimochic Project, '
                         'fed in part by Cordillera Blanca glacier runoff. Photo by Mark Carey.',
                 alt='A concrete canal and large pipes run across bare desert towards a green irrigated valley.'),
        ],
    ),
    9: dict(
        folder='Impacts cascading hazards', start=4,
        authors=[('Joyce Kimutai', 'Kenya Meteorological Services Authority and World Weather Attribution, '
                                   'Imperial College London')],
        # Its three photos (a weather station, two rain-gauge scenes) came without captions or a
        # credit, so they are held back until the author sends them (27 Nov 2026). To restore
        # them, uncomment these lines and re-run the import.
        # figures=[
        #     dict(after='Managing these interconnected risks requires knowing', kind='fig',
        #          src='IMG_20240110_133710_476.jpg', out='story-09-weather-station.jpg',
        #          box=(0, 0, 1, 0.88),                                  # drops the phone's camera watermark
        #          alt='A fenced automatic weather station on a lawn; its sign reads Kenya Water Security and '
        #              'Climate Resilience Project, Automatic Weather Station, Nzoia Sugar Factory.'),
        #     dict(after='Strengthening mountain observation systems', kind='gallery',
        #          items=[
        #              dict(src='IMG-20240124-WA0030.jpg', out='story-09-rain-gauge-a.jpg', aspect=(3, 4),
        #                   alt='A man checks his phone beside a manual rain gauge in a fenced field.'),
        #              dict(src='IMG_20240111_151857_786.jpg', out='story-09-rain-gauge-b.jpg',
        #                   aspect=(3, 4), centre=(0.5, 0.53),             # the people, without the watermark
        #                   alt='Three people beside a manual rain gauge on a concrete base, one holding its '
        #                       'measuring cylinder; farm machinery behind.'),
        #          ]),
        # ],
    ),
    21: dict(
        folder='Legal Action', start=7,
        authors=[('C. Huggel', 'University of Zurich'), ('L. U. Arenson', 'BGC Engineering'),
                 ('W. Haeberli', 'University of Zurich'), ('M. Mergili', 'University of Graz'),
                 ('R. Muñoz', 'University of Zurich'), ('R. Verheyen', 'Rechtsanwälte Günther'),
                 ('N. Walker-Crawford', 'Imperial College London and London School of Economics')],
        image=dict(src='Cover image_Lake Palcacocha with siphons in place_Image credit Christian Huggel.JPG',
                   out='story-21-palcacocha.jpg',
                   caption='Lake Palcacocha with siphons in place. Photo: Christian Huggel.',
                   alt='Workers in orange vests among large black siphon pipes on the shore of a glacial lake '
                       'below ice-covered peaks.'),
        figures=[dict(
            heading='Figure', kind='fig', media='word/media/image1.png', out='story-21-network.jpg',
            alt='Diagram linking Lake Palcacocha to GLOF risks, fresh water and the local population, and to '
                'rock and ice avalanches, lake monitoring, government agencies, scientific and legal experts, '
                'the legal case Lliuya vs RWE, and greenhouse gas emissions and climate change.')],
    ),
}


# ---------------------------------------------------------------------------
# reading the drafts
# ---------------------------------------------------------------------------
def paragraphs(z):
    """The document's non-empty paragraphs, keeping bold, italic and superscript runs."""
    root = ET.fromstring(z.read('word/document.xml'))
    out = []
    for p in root.iter(W + 'p'):
        ppr = p.find(W + 'pPr')
        numbered = ppr is not None and ppr.find(W + 'numPr') is not None
        runs, notes = [], 0
        for r in p.iter(W + 'r'):
            rpr = r.find(W + 'rPr')
            bold = italic = sup = False
            if rpr is not None:
                b = rpr.find(W + 'b'); bold = b is not None and b.get(W + 'val') not in ('0', 'false')
                i = rpr.find(W + 'i'); italic = i is not None and i.get(W + 'val') not in ('0', 'false')
                v = rpr.find(W + 'vertAlign'); sup = v is not None and v.get(W + 'val') == 'superscript'
            text = ''.join((t.text or '') for t in r.iter(W + 't'))
            if r.find(W + 'tab') is not None:
                text += ' '
            if r.find(W + 'footnoteReference') is not None:
                runs.append(('\0', bold, italic, True))           # a footnote mark: resolved below
                continue
            if text:
                runs.append((text, bold, italic, sup))
        # a footnote mark followed by a superscript (story 4's "a") is the author's own mark;
        # otherwise it is numbered the way Word numbers it
        fixed = []
        for j, run in enumerate(runs):
            if run[0] == '\0':
                if j + 1 < len(runs) and runs[j + 1][3]:
                    continue
                notes += 1
                run = (str(notes), run[1], run[2], True)
            fixed.append(run)
        runs = fixed
        txt = ''.join(t for t, *_ in runs)
        if txt.strip():
            bold_only = all(b for t, b, *_ in runs if t.strip())
            out.append(dict(runs=runs, text=txt.strip(), numbered=numbered, heading=bold_only))
    return out


def footnotes(z):
    if 'word/footnotes.xml' not in z.namelist():
        return []
    root = ET.fromstring(z.read('word/footnotes.xml'))
    out = []
    for fn in root.iter(W + 'footnote'):
        if fn.get(W + 'type') in ('separator', 'continuationSeparator', 'continuationNotice'):
            continue
        runs = []
        for r in fn.iter(W + 'r'):
            rpr = r.find(W + 'rPr')
            italic = sup = False
            if rpr is not None:
                i = rpr.find(W + 'i'); italic = i is not None and i.get(W + 'val') not in ('0', 'false')
                v = rpr.find(W + 'vertAlign'); sup = v is not None and v.get(W + 'val') == 'superscript'
            text = ''.join((t.text or '') for t in r.iter(W + 't'))
            if text:
                runs.append((text, False, italic, sup))
        if runs:
            out.append(runs)
    return out


SUP = '⁰¹²³⁴⁵⁶⁷⁸⁹'
CITE = re.compile(r'(?<!\bm)(?<!\bkm)[' + SUP + r']+(?:[˒,⁻–\-][' + SUP + r']+)*')   # not the m³ of a volume


def to_html(runs):
    """Runs to inline HTML: <sup> for superscripts, <em> for italics; citations normalised."""
    s = ''
    for t, b, i, sup in runs:
        e = html.escape(t, quote=False)
        if sup:
            e = '<sup>' + e.strip() + '</sup>'
        elif i and e.strip():
            lead, core, tail = re.match(r'(\s*)(.*?)(\s*)$', e, re.S).groups()
            e = lead + '<em>' + core + '</em>' + tail
        s += e
    s = re.sub(r'</em>(\s*)<em>', r'\1', s).replace('</sup><sup>', '')
    s = CITE.sub(lambda m: '<sup>' + m.group(0).translate(str.maketrans(SUP + '˒⁻', '0123456789,–')) + '</sup>', s)
    s = s.replace('</sup><sup>', '')
    s = re.sub(r'</sup>(?=[A-Za-z])', '</sup> ', s)                 # "…Andes.¹¹˒¹²In the face" lost its space
    s = re.sub(r"(?<=[A-Za-z])'(?=[A-Za-z])", '’', s)              # straight apostrophes inside words
    s = re.sub(r' {2,}', ' ', s)
    return s.strip()


def strip_wrapping_em(s):
    m = re.fullmatch(r'<em>(.*)</em>', s, re.S)
    return m.group(1) if m and '<em>' not in m.group(1) else s


URL = re.compile(r'https?://[^\s<]+|\bdoi:\s*10\.\d{4,9}/[^\s<]+|(?<![/\w.])10\.\d{4,9}/[^\s<]+', re.I)


def linkify(s):
    def sub(m):
        u = m.group(0)
        tail = ''
        while u and u[-1] in '.,;:':
            tail = u[-1] + tail; u = u[:-1]
        if u.endswith(')') and u.count('(') < u.count(')'):
            tail = ')' + tail; u = u[:-1]
        href = u if u.lower().startswith('http') else 'https://doi.org/' + re.sub(r'^doi:\s*', '', u, flags=re.I)
        return f'<a href="{href}" target="_blank" rel="noopener">{u}</a>{tail}'
    return URL.sub(sub, s)


# ---------------------------------------------------------------------------
# the photographs
# ---------------------------------------------------------------------------
def to_srgb(im):
    icc = im.info.get('icc_profile')
    if icc:
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            if 'srgb' not in ImageCms.getProfileDescription(src).lower():
                return ImageCms.profileToProfile(im, src, ImageCms.createProfile('sRGB'), outputMode='RGB')
        except (ImageCms.PyCMSError, OSError):
            pass
    return im


def photo(im, out, longest, aspect=None, centre=(0.5, 0.5), box=None):
    im = to_srgb(ImageOps.exif_transpose(im))
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        flat = Image.new('RGB', im.size, 'white'); flat.paste(im, mask=im.split()[-1]); im = flat
    im = im.convert('RGB')
    if box:
        w, h = im.size
        im = im.crop((round(box[0] * w), round(box[1] * h), round(box[2] * w), round(box[3] * h)))
    if aspect:
        im = ImageOps.fit(im, (im.width, round(im.width * aspect[1] / aspect[0]))
                          if im.width * aspect[1] / aspect[0] <= im.height
                          else (round(im.height * aspect[0] / aspect[1]), im.height),
                          Image.LANCZOS, centering=centre)
    im.thumbnail((longest, longest), Image.LANCZOS)
    IMAGES.mkdir(exist_ok=True)
    im.save(IMAGES / out, 'JPEG', quality=QUALITY, optimize=True, progressive=True)   # no EXIF, GPS or XMP carried
    check = Image.open(IMAGES / out)
    assert not check.getexif() and 'xmp' not in check.info, out
    return dict(src='images/' + out, w=im.width, h=im.height)


def graphics(folder):
    return folder / 'Graphics'


# ---------------------------------------------------------------------------
# one story
# ---------------------------------------------------------------------------
# Names that keep their capital in a title or a subheading; add to the list when one brings a new name.
NAMES = {'Kenya', 'Palcacocha', 'Blatten', 'Mount', 'Sinai', 'Hindu', 'Kush', 'Himalaya', 'Kilimanjaro', 'Andes'}


def sentence_case(title):
    """The drafts capitalise every word of a title or a subheading; the page sets it as a sentence:
    a capital on the first word, on the first after a colon, and on names."""
    out, start = [], True
    for w in title.split(' '):
        core = re.sub(r'’s$', '', w.strip('“”‘’"\'?!.,:;()'))
        if not (start or core in NAMES or core.isupper()):
            w = w.lower()
        out.append(w)
        start = w.endswith(':')
    return ' '.join(out)


def build(num, cfg):
    folder = next(p for p in BOOK.iterdir() if re.sub(r'^\d+\.\s*', '', p.name).startswith(cfg['folder']))
    docx = next(p for p in folder.glob('*.docx') if not p.name.startswith('~$'))
    z = zipfile.ZipFile(docx)
    ps = paragraphs(z)
    title = html.escape(sentence_case(re.sub(r"(?<=[A-Za-z])'(?=[A-Za-z])", '’', ps[0]['text'])), quote=False)

    ref_at = next(i for i, p in enumerate(ps) if p['heading'] and p['text'].rstrip('s').lower() == 'reference')
    story, refs_p = ps[cfg['start']:ref_at], ps[ref_at + 1:]

    def figure(f):
        if f['kind'] == 'gallery':
            items = []
            for it in f['items']:
                d = photo(Image.open(graphics(folder) / it['src']), it['out'], HALF,
                          aspect=it.get('aspect'), centre=it.get('centre', (0.5, 0.5)))
                d.update(alt=it['alt'], caption=it.get('caption', ''))
                items.append(d)
            return dict(t='gallery', items=items, caption=f.get('caption', ''))
        if f['kind'] == 'zones':
            items = []
            for j, (zf, name_, label, rng, cy) in enumerate(f['items'], 1):
                slug = re.sub(r'[^a-z]+', '-', label.lower()).strip('-')
                d = photo(Image.open(graphics(folder) / zf / name_), f'story-03-zone-{j}-{slug}.jpg', HALF,
                          aspect=(3, 1), centre=(0.5, cy))
                d.update(name=label, range=rng)
                items.append(d)
            return dict(t='zones', items=items, caption=f.get('caption', ''))
        if 'media' in f:
            d = photo(Image.open(io.BytesIO(z.read(f['media']))), f['out'], FULL)
        else:
            d = photo(Image.open(graphics(folder) / f['src']), f['out'], FULL, box=f.get('box'))
        return dict(t='fig', alt=f['alt'], caption=f.get('caption', ''), **d)

    figs = cfg.get('figures', [])
    body, notes, tail = [], [], []
    k = 0
    while k < len(story):
        p = story[k]
        text = p['text']
        hit = [f for f in figs if f.get('marker') == text]
        if hit:
            body.append(figure(hit[0])); k += 1; continue
        hit = [f for f in figs if f.get('heading') == text and p['heading']]
        if hit:                                                   # "Figure" + "Figure caption: …"
            f = dict(hit[0])
            nxt = story[k + 1]['text'] if k + 1 < len(story) else ''
            if nxt.lower().startswith('figure caption:'):
                f['caption'] = re.sub(r'^(?:<[^>]+>)*\s*figure caption:\s*', '', to_html(story[k + 1]['runs']),
                                      flags=re.I)
                k += 1
            tail.append(figure(f)); k += 1; continue
        if text.startswith('*') or text.lower().startswith('note:'):
            notes.append(dict(t='note', x=strip_wrapping_em(to_html(p['runs'])))); k += 1; continue
        if p['heading']:
            body.append(dict(t='sub', x=html.escape(sentence_case(text), quote=False))); k += 1; continue
        body.append(dict(t='p', x=to_html(p['runs'])))
        for f in figs:
            if f.get('after') and text.startswith(f['after']):
                body.append(figure(f))
        k += 1

    if cfg.get('footnotes'):
        for runs in footnotes(z):
            notes.append(dict(t='note', x=strip_wrapping_em(to_html(runs))))

    if cfg.get('mark'):                           # the author's own footnote mark, set as * like the rest
        own = '<sup>%s</sup>' % cfg['mark']
        for b in body:
            if 'x' in b:
                b['x'] = b['x'].replace(own, '*')
        for b in notes:
            b['x'] = re.sub('^' + re.escape(own) + r'\s*', '*', b['x'])

    lead = body.pop(0)['x']
    refs, n = [], 0
    for p in refs_p:
        m = re.match(r'\s*(\d+)\.\s*', p['text'])
        n = int(m.group(1)) if m else n + 1
        x = to_html(p['runs'])
        if m:
            x = re.sub(r'^\s*\d+\.\s*', '', x, count=1)
        refs.append(dict(n=n, x=linkify(strip_wrapping_em(x))))

    entry = dict(num=num, title=title, authors=cfg['authors'], lead=lead,
                 body=body + tail + notes, refs=refs, source=docx.name)
    if 'image' in cfg:
        im = cfg['image']
        d = photo(Image.open(graphics(folder) / im['src']), im['out'], FULL)
        entry['image'] = dict(d, alt=im['alt'], caption=im['caption'])
    report(entry)
    return entry


def report(e):
    """Do the in-text citations and the reference list agree?"""
    cited = set()
    for b in [dict(x=e['lead'])] + e['body']:
        for s in re.findall(r'<sup>([^<]*)</sup>', b.get('x', '')):
            for part in re.split(r'[,\s]+', s):
                r = re.match(r'^(\d+)(?:[–-](\d+))?$', part)
                if r:
                    a, z = int(r.group(1)), int(r.group(2) or r.group(1))
                    cited.update(range(a, z + 1))
    listed = {r['n'] for r in e['refs']}
    figs = sum(1 for b in e['body'] if b['t'] in ('fig', 'gallery', 'zones'))
    print(f"story {e['num']:2d}: {len(e['body']):2d} blocks, {figs} figures, {len(e['refs']):2d} references"
          + (f"; cited but not listed {sorted(cited - listed)}" if cited - listed else '')
          + (f"; listed but never cited {sorted(listed - cited)}" if listed - cited else ''))


# ---------------------------------------------------------------------------
# writing stories-data.js
# ---------------------------------------------------------------------------
def js(s):
    return "'" + s.replace('\\', '\\\\').replace("'", "\\'").replace('\n', ' ') + "'"


def js_obj(d, keys):
    parts = []
    for k in keys:
        if k not in d:
            continue
        v = d[k]
        parts.append(f'{k}: ' + (js(v) if isinstance(v, str) else str(v)))
    return '{ ' + ', '.join(parts) + ' }'


def entry_js(e, kept):
    L = ['  {',
         f"    // imported from \"{e['source']}\" by tools/import-stories.py: re-running it overwrites this entry",
         f"    num: {e['num']},",
         f"    title: {js(e['title'])},"]
    L += [f'    {k}: {v},' for k, v in kept]
    L.append('    authors: [')
    L += [f"      {{ name: {js(n)}, institution: {js(i)} }}" + (',' if j < len(e['authors']) - 1 else '')
          for j, (n, i) in enumerate(e['authors'])]
    L += ['    ],', "    status: 'draft',"]
    if 'image' in e:
        L.append('    image: ' + js_obj(e['image'], ['src', 'w', 'h', 'alt', 'caption']) + ',')
    L.append(f"    lead: {js(e['lead'])},")
    L.append('    body: [')
    blocks = []
    for b in e['body']:
        if b['t'] == 'fig':
            blocks.append('      ' + js_obj(b, ['t', 'src', 'w', 'h', 'alt', 'caption']))
        elif b['t'] == 'gallery':
            items = ',\n'.join('        ' + js_obj(it, ['src', 'w', 'h', 'alt', 'caption']) for it in b['items'])
            blocks.append("      { t: 'gallery', items: [\n" + items + '\n      ]'
                          + (f", caption: {js(b['caption'])}" if b['caption'] else '') + ' }')
        elif b['t'] == 'zones':
            items = ',\n'.join('        ' + js_obj(it, ['src', 'w', 'h', 'name', 'range']) for it in b['items'])
            blocks.append("      { t: 'zones', items: [\n" + items + '\n      ]'
                          + (f", caption: {js(b['caption'])}" if b['caption'] else '') + ' }')
        else:
            blocks.append(f"      {{ t: '{b['t']}', x: {js(b['x'])} }}")
    L.append(',\n'.join(blocks))
    L.append('    ],')
    L.append('    refs: [')
    L.append(',\n'.join(f"      {{ n: {r['n']}, x: {js(r['x'])} }}" for r in e['refs']))
    L.append('    ]')
    L.append('  }')
    return '\n'.join(L)


def objects(src, start):
    """Spans of the top-level { … } objects in the array that opens at `start`."""
    spans, depth, i, q = [], 0, start, None
    while i < len(src):
        ch = src[i]
        if q:
            if ch == '\\':
                i += 2; continue
            if ch == q:
                q = None
        elif ch in '\'"`':
            q = ch
        elif ch == '/' and src[i + 1] == '/':
            i = src.index('\n', i); continue
        elif ch == '/' and src[i + 1] == '*':
            i = src.index('*/', i) + 2; continue
        elif ch == '{':
            depth += 1
            if depth == 1:
                s0 = i
        elif ch == '}':
            depth -= 1
            if depth == 0:
                spans.append((s0, i + 1))
        elif ch == ']' and depth == 0:
            break
        i += 1
    return spans


def write(entries):
    src = DATA.read_text()
    start = src.index('const STORIES = [') + len('const STORIES = [')
    for s0, s1 in reversed(objects(src, start)):
        obj = src[s0:s1]
        num = int(re.search(r'\bnum:\s*(\d+)', obj).group(1))
        if num not in entries:
            continue
        kept = []
        for k in ('slug', 'share', 'topic', 'label', 'tags'):
            m = re.search(r'\b' + k + r":\s*('(?:[^'\\]|\\.)*'|\[[^\]]*\])", obj)
            if m:
                kept.append((k, m.group(1)))
        src = src[:s0] + entry_js(entries[num], kept).lstrip() + src[s1:]
    DATA.write_text(src)


def main():
    want = [int(a) for a in sys.argv[1:]] or sorted(STORIES)
    write({n: build(n, STORIES[n]) for n in want})


if __name__ == '__main__':
    main()
