"""
Zoom clip for the Kilimanjaro story (number 23), made from its own Figure 2.

The figure is a finished drawing, an Illustrator export based on kili.py and
edited by hand, so the clip is not drawn again: it is that drawing without its
labels and its rainfall arrows, set on the clips' canvas and sky. The drawing is
in the light colours; NIGHT turns them into the dark theme's, with the same
pairs kili.py uses.

    python3 kiliclip.py FIGURE.svg OUTDIR            story-23-light.svg and story-23-dark.svg
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

NS = 'http://www.w3.org/2000/svg'
W, H = 1800, 1300                                        # the clips' canvas; the page shows its middle 16:9 band
DROP = {'Sky', 'Labels', 'Water-cycle'}                  # groups left out: the figure's own sky, its words, the rainfall arrows
SCALE = 1.04                                             # size of the drawing on the canvas — adjust here
CENTRE = (985, 650)                                      # the drawing's middle, set on the middle of the canvas — adjust here
SKY = {'light': ('#A9CDE8', '#E4F0F8'), 'dark': ('#12303F', '#0B1F2E')}      # top, bottom — adjust here

# light colour -> dark colour — adjust the dark theme here
NIGHT = {
    # ground and land cover
    '#d6c894': '#5E5A3E', '#9cc4a0': '#2F5A48', '#7fb0d6': '#2F6F9E', '#bac598': '#3C4B34', '#7e9e85': '#1F3B32',
    '#a6a273': '#3E4430', '#b4bf98': '#4A5A44', '#cdd5ae': '#5E6C52', '#cbc8c2': '#4B4F55', '#dceaf4': '#B4CADC',
    '#a9b8c4': '#3C5266', '#afc08c': '#4A5E3A', '#d3c48e': '#6A6440', '#c9bfa2': '#4A4538', '#6e9b6a': '#4F7A52',
    # trees: shaded side and lit side of each belt
    '#6b6a3e': '#2E301F', '#a39e66': '#5E6240', '#5c6842': '#252D1F', '#97a26f': '#536546', '#4e6545': '#1B2B1F',
    '#8ba579': '#49684C', '#3f6349': '#12281F', '#7fa982': '#3E6B52',
    # the cut faces
    '#b2bcc6': '#283443', '#c5c1cb': '#3C3E49', '#e3dbc0': '#4A473F', '#d7c7a5': '#554E3B', '#a69c8c': '#2F2F2B',
    '#9da6af': '#212D3A', '#adaab3': '#32343F', '#c6c0aa': '#3D3D36', '#bdaf94': '#474133', '#938c7f': '#282825',
    # water, shade, lines, the pale edge round the marks
    '#2e7eb5': '#5FB4E8', '#3b4e5a': '#07131C', '#2b3a45': '#C3D3DD', '#fbfdfe': '#0B1F2E',
    # people, animals, buildings, clouds
    '#3a4048': '#E8DFCC', '#6a6152': '#D9CFBD', '#ede3d2': '#B9AE98', '#b79b70': '#9A8458', '#8c6e4a': '#8A7458',
    '#c9b98a': '#6A6048', '#b9ae95': '#9C9480', '#ffffff': '#DCE8F1', '#fff': '#DCE8F1',
}


def clip(src, theme):
    ET.register_namespace('', NS)
    root = ET.parse(src).getroot()
    tag = lambda e: e.tag.replace('{%s}' % NS, '')
    keep, defs = [], []
    for e in root:
        if tag(e) == 'defs':
            defs = [d for d in e if tag(d) != 'linearGradient']          # they belong to the sky and the arrows
        elif e.get('id') not in DROP:
            keep.append(e)
    for top in keep + defs:
        for e in top.iter():
            e.tail = e.text = None
            for k in ('fill', 'stroke'):
                v = e.get(k, '').lower()
                if theme == 'dark' and v.startswith('#'):
                    e.set(k, NIGHT[v])                    # a colour not in the table stops the script
    body = ''.join(ET.tostring(e, encoding='unicode') for e in keep)
    extra = ''.join(ET.tostring(e, encoding='unicode') for e in defs)
    body, extra = (re.sub(r' xmlns(:\w+)?="[^"]+"', '', s) for s in (body, extra))
    a, b = SKY[theme]
    return (f'<svg xmlns="{NS}" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><defs>'
            f'<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>'
            f'{extra}</defs><g id="Sky"><rect width="{W}" height="{H}" fill="url(#sky)"/></g>'
            f'<g id="Kilimanjaro" transform="translate({W / 2 - CENTRE[0] * SCALE:.1f} {H / 2 - CENTRE[1] * SCALE:.1f}) scale({SCALE})">{body}</g></svg>')


if __name__ == '__main__':
    src, out = sys.argv[1:3]
    for theme in ('light', 'dark'):
        f = os.path.join(out, f'story-23-{theme}.svg')
        open(f, 'w').write(clip(src, theme))
        print('wrote', f)
