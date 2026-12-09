#!/usr/bin/env python3
"""Wire stories-data.js into the bundled index.html.

The Claude Design export stores the whole page as a JSON-escaped string inside
<script type="__bundler/template">. This decodes that string, patches the
component so it takes its story content from window.MRI_CONTENT instead of the
generated "Story one..twenty-five" placeholders, and re-encodes it.

Idempotent: running it twice is a no-op (it detects the marker and skips).
Re-run after dropping a fresh Claude Design export over index.html.

Usage:  python3 tools/apply-content.py
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"
MARKER = "/* __MRI_CONTENT_WIRED__ */"

TEMPLATE_RE = re.compile(
    r'(<script type="__bundler/template"[^>]*>)(.*?)(</script>)', re.S
)

# --- 1. pull editorial content out of the generated placeholders ------------
MERGE_ANCHOR = "\n    this.placeholderImgs ="
MERGE_CODE = """
    %s
    // Editorial content comes from stories-data.js so that a fresh Claude
    // Design export cannot overwrite it. Edit story text in that file.
    const _c = window.MRI_CONTENT || {};
    const _byNum = {};
    (_c.STORIES || []).forEach(s => { _byNum[s.num] = s; });
    this.stories.forEach(s => {
      const d = _byNum[s.num];
      if (!d) return;
      if (d.title) s.title = d.title;
      if (d.tags && d.tags.length) s.tags = d.tags;
      s.topic = d.topic || '';
      s.authors = d.authors || [];
      s.status = d.status || 'pending';
      s.lead = d.lead || '';
      s.body = d.body || [];
      s.image = d.image || null;
    });
    // The number a reader sees is the story's position on the climb, so the
    // path reads 01 at the bottom to 25 at the summit. The editorial number
    // from stories-data.js is kept as `storyNum`, because that is the key the
    // plate's marker table is built on — and because it is what the print
    // edition and any external reference use. The two are deliberately
    // separate: renumbering the climb must never renumber the content.
    const _plate = window.MRI_PLATE;
    if (_plate && _plate.stories && _plate.stories.length) {
      const _pos = {};
      _plate.stories.forEach((st, i) => { _pos[st.num] = i + 1; });
      this.stories.forEach(s => {
        s.storyNum = s.num;
        s.climbNum = _pos[s.num] || s.num;
      });
      // the index lists them in the same order the mountain does
      this.stories.sort((a, b) => a.climbNum - b.climbNum);
      this.stories.forEach(s => { s.num = s.climbNum; });
    } else {
      this.stories.forEach(s => { s.storyNum = s.num; });
    }

    if (_c.TAG_VOCABULARY) this.allTags = ['All'].concat(_c.TAG_VOCABULARY);
    if (_c.TAG_COLORS) this.themeColors = _c.TAG_COLORS;
    this.pendingText = _c.PENDING_TEXT || 'This story is in development.';
""" % MARKER

# --- 2. feed the open story's own text into the existing panel slots --------
RENDER_ANCHOR = "\n    return {\n      tagChips,"
RENDER_CODE = """
    // Map the story's body blocks onto the slots the panel markup already has:
    // a lead, the paragraphs before the pull quote, the quote, and the rest.
    let _lead = '', _pA = [], _pB = [], _quote = '', _authors = '';
    if (openStory) {
      _authors = (openStory.authors || [])
        .map(a => (a.institution ? a.name + ', ' + a.institution : a.name))
        .join('  \\u00b7  ');
      if (openStory.status === 'draft') {
        _lead = openStory.lead || '';
        const _b = openStory.body || [];
        // Paragraphs may carry inline <em>/<strong>. The template DSL escapes
        // strings, so hand back React nodes instead to keep the emphasis.
        const _html = s => React.createElement('span', {
          dangerouslySetInnerHTML: { __html: s }
        });
        const _txt = b => _html(b.t === 'sub' ? b.x.toUpperCase() : b.x);
        const _qi = _b.findIndex(b => b.t === 'quote');
        if (_qi >= 0) {
          _quote = _b[_qi].x;
          _pA = _b.slice(0, _qi).map(_txt);
          _pB = _b.slice(_qi + 1).map(_txt);
        } else {
          _pA = _b.map(_txt);
        }
      } else {
        _lead = this.pendingText;
      }
    }

    // Cross-cutting figures, from figures-data.js. Independent of the stories.
    const _fg = window.MRI_FIGURES || {};
    const _figs = _fg.FIGURES || [];
    const _fi = Math.min(this.state.figIdx || 0, Math.max(0, _figs.length - 1));
    const _fcur = _figs[_fi] || null;
    // A live figure (figures-data.js `embed`) is an empty host that
    // embeds.js draws into, e.g. <div data-mri-timeline>.
    const _fhost = {};
    if (_fcur && _fcur.embed) _fhost['data-mri-' + _fcur.embed] = '';
    const _figChips = _figs.map((f, i) => ({
      name: f.title,
      fw: i === _fi ? '600' : '500',
      bg: i === _fi ? '#3a3630' : 'transparent',
      color: i === _fi ? '#ffffff' : '#55503f',
      bc: i === _fi ? '#3a3630' : 'rgba(58,54,48,.35)',
      onPick: () => this.setState({ figIdx: i })
    }));
"""

# --- 4. the cross-cutting figures section ---------------------------------
# Four quiet cards, each a still of its figure; a card opens that figure, live,
# full screen with its introduction (figcards.js draws both into this empty
# host). Nothing moves until a reader asks for it. Sits between the
# introduction and the journey (his order since 7 Dec 2026: the figures first).
FIGURES_SECTION = """
<!-- ============ FIGURES ============ -->
<section id="figures" data-screen-label="Figures" data-mri-figcards="" style="scroll-margin-top:80px"></section>

"""

# --- the print edition ----------------------------------------------------
# The COMPANION VOLUME card in "About this publication", with its PDF button.
# Off until the PDF exists (4 Dec 2026). To bring it back: set this to True,
# and give the button its link and the line under it its date, because the
# export has "#" and 11 December 2026 there. Until then the anniversary logo
# stands in its place.
PRINT_EDITION = False
PRINT_CARD_RE = re.compile(
    r'    <div style="flex:1 1 280px;[^"]*">\n'
    r'      <div style="[^"]*">COMPANION VOLUME</div>.*?\n    </div>\n', re.S
)
END_LOGO = ('    <div data-mri-logo-end="" role="img" '
            'aria-label="Mountain Research Initiative, 25 years"></div>\n')
# With the card gone the text would run on towards the logo; this keeps its
# lines readable. Adjust the text width here.
ABOUT_TEXT_OLD = '<div style="flex:2 1 380px">'
ABOUT_TEXT_ALONE = '<div style="flex:1 1 380px;max-width:640px">'

# The About text and the credits live in about-data.js; about.js draws them
# into this host (see the About step in main()).
ABOUT_PARA_RE = re.compile(r'<p style="[^"]*">For 25 years, the Mountain Research Initiative[^<]*</p>')
ABOUT_HOST = '<div data-mri-about=""></div>'

LABEL_OLD = ("white-space:nowrap;pointer-events:none;font:italic 600 15px 'Source Serif 4',Georgia,serif;color:#134e7f;background:rgba(250,246,236,.88);padding:1px 7px;border-bottom:1px solid #134e7f")
LABEL_NEW = ("white-space:nowrap;pointer-events:none;font:600 15px 'Source Serif 4',Georgia,serif;color:#DCE8F1;background:rgba(6,26,41,.92);padding:2px 9px;border-radius:2px;border-bottom:1px solid #4FA3D9")

REPLACEMENTS = [
    # a slot in component state for which figure is on stage
    (
        "this.state = { activeTag: null, openId: null, hoverId: null };",
        "this.state = { activeTag: null, openId: null, hoverId: null, figIdx: 0 };",
    ),
    # per-story text instead of the single shared block
    (
        "      lead: this.lead,\n      parasA: this.parasA,\n      parasB: this.parasB,",
        "      lead: _lead,\n      parasA: _pA,\n      parasB: _pB,\n"
        "      authorLine: _authors,\n      quote: _quote,\n"
        "      hasQuote: !!_quote,\n      storyTopic: openStory ? (openStory.topic || '') : '',\n"
        "      figChips: _figChips,\n"
        "      figImg: !_fcur ? null : _fcur.embed\n"
        "        ? React.createElement('div', Object.assign({ key: 'fig-' + _fcur.id }, _fhost))\n"
        "        : React.createElement('img', {\n"
        "        src: _fcur.src, alt: _fcur.alt,\n"
        "        style: { position: 'absolute', inset: 0, width: '100%', height: '100%',\n"
        "                 objectFit: 'contain', display: 'block' }\n"
        "      }),\n"
        "      figAspect: _fcur && _fcur.embed ? 'auto' : '16/9',\n"
        "      figPad: _fcur && _fcur.embed ? 'clamp(14px,2.4vw,26px)' : '0',\n"
        "      figSubtitle: _fcur ? _fcur.subtitle : '',\n"
        "      figIntro: _fcur ? (_fcur.intro || '') : '',\n"
        "      figIntroWidth: (_fcur && _fcur.introWidth) || '86ch',\n"
        "      figHasIntro: !!(_fcur && _fcur.intro),\n"
        "      figCaption: _fcur ? _fcur.caption : '',\n"
        "      figHasCaption: !!(_fcur && _fcur.caption),\n"
        "      figEyebrow: _fg.FIGURES_EYEBROW || '',\n"
        "      figHeading: _fg.FIGURES_HEADING || '',\n"
        "      figStandfirst: _fg.FIGURES_STANDFIRST || '',",
    ),
    # Marker positions come from the generated plate. plate.js builds its
    # geometry synchronously at load, before the component is constructed, so
    # the table is already there by the time this runs. The original
    # expression is kept as a fallback: if plate.js is removed the markers
    # fall back onto the old artwork's coordinates rather than stacking at 0.
    (
        "        px: +(mx / 12).toFixed(2),\n        py: +(s.y / 6).toFixed(2),",
        "        px: (window.MRI_PLATE && window.MRI_PLATE.nodes[s.storyNum])\n"
        "          ? window.MRI_PLATE.nodes[s.storyNum].px : +(mx / 12).toFixed(2),\n"
        "        py: (window.MRI_PLATE && window.MRI_PLATE.nodes[s.storyNum])\n"
        "          ? window.MRI_PLATE.nodes[s.storyNum].py : +(s.y / 6.75).toFixed(2),",
    ),
    # The colour-coded dot on each filter chip. The twelve-colour theme
    # palette is no longer used to carry meaning — selection is carried by the
    # chip's own fill — so the dot is removed rather than restyled.
    (
        '<span style="width:7px;height:7px;border-radius:50%;'
        'background:{{ t.dot }};display:{{ t.dotDisplay }}"></span>',
        '',
    ),
    # --- the hover label on the mountain ---------------------------------
    # Upright, not italic. Its cream ground also had to go: on the night plate
    # it held a light blue on near-white, which was unreadable.
    (
        'position:absolute;left:38px;top:50%;transform:translateY(-50%);' + LABEL_OLD,
        'position:absolute;left:38px;top:50%;transform:translateY(-50%);' + LABEL_NEW,
    ),
    (
        'position:absolute;right:38px;top:50%;transform:translateY(-50%);' + LABEL_OLD,
        'position:absolute;right:38px;top:50%;transform:translateY(-50%);' + LABEL_NEW,
    ),
    # The hotspot wrappers are siblings in document order, so a label belonging
    # to an early marker was painted under every later marker's circle. Give
    # the hovered one a stacking context above the rest.
    (
        'width:40px;height:40px;transform:translate(-50%,-50%);animation:mjPop',
        'width:40px;height:40px;z-index:{{ s.zIdx }};transform:translate(-50%,-50%);animation:mjPop',
    ),
    # the footer row no longer pushes them to opposite ends
    (
        '<div style="display:flex;justify-content:space-between;gap:12px;'
        'border-top:1px solid rgba(58,54,48,.3);padding-top:22px;margin-top:34px">',
        '<div style="display:flex;gap:9px;'
        'border-top:1px solid rgba(58,54,48,.3);padding-top:22px;margin-top:34px">',
    ),
    # --- moving between stories ------------------------------------------
    # The arrows share the reader's header row, on the close button's line:
    # navigation on the left with the altitude, the way out on the right. The
    # left side is its own group so the row still has exactly two children and
    # space-between keeps doing the work.
    (
        '<div style="display:flex;justify-content:space-between;align-items:center;'
        'gap:12px;margin-bottom:22px">\n'
        '          <div style="font:500 11.5px Jost,sans-serif;letter-spacing:.18em;'
        'color:#7d7666">~{{ open.elev }} M</div>\n',
        '<div style="display:flex;justify-content:space-between;align-items:center;'
        'gap:12px;margin-bottom:22px">\n'
        '          <div style="display:flex;align-items:center;gap:9px">\n'
        '            <sc-if value="{{ hasPrev }}" hint-placeholder-val="{{ false }}">\n'
        '              <button sc-camel-on-click="{{ goPrev }}" aria-label="Previous story" '
        'style="__ARROW__" style-hover="__HOVER__">\u2190</button>\n'
        '            </sc-if>\n'
        '            <sc-if value="{{ hasNext }}" hint-placeholder-val="{{ true }}">\n'
        '              <button sc-camel-on-click="{{ goNext }}" aria-label="Next story" '
        'style="__ARROW__" style-hover="__HOVER__">\u2192</button>\n'
        '            </sc-if>\n'
        '          </div>\n',
    ),
    # Both pairs are arrows alone. Carrying the neighbouring story's title made
    # the buttons wide and uneven, and repeated a title the reader is about to
    # see anyway.
    (
        'style="cursor:pointer;font:500 13px Jost,sans-serif;color:#0067b2;'
        'background:transparent;border:1.5px solid #0067b2;border-radius:999px;'
        'padding:10px 20px" style-hover="background:#0067b2;color:#fff">'
        '\u2190 {{ prevTitle }}</button>',
        'aria-label="Previous story" style="__ARROW__" '
        'style-hover="__HOVER__">\u2190</button>',
    ),
    (
        'style="cursor:pointer;margin-left:auto;font:500 13px Jost,sans-serif;color:#0067b2;'
        'background:transparent;border:1.5px solid #0067b2;border-radius:999px;'
        'padding:10px 20px" style-hover="background:#0067b2;color:#fff">'
        '{{ nextTitle }} \u2192</button>',
        'aria-label="Next story" style="__ARROW__" '
        'style-hover="__HOVER__">\u2192</button>',
    ),
    # author byline: "Name, Institution", standard across all stories
    (
        ">A. Author &amp; B. Author — Placeholder Institution<",
        ">{{ authorLine }}<",
    ),
    # The whole navigation, rewritten in one replacement so the three changes
    # to it cannot collide: Data Visualisations is added first, before the
    # Journey, in the order of the page's sections; Print Edition is dropped, because the theme control now sits in
    # that corner and the print edition belongs in the About section
    # (see PRINT_EDITION); and About takes the highlight in its place,
    # so the menu keeps exactly one highlighted item. The bar is MRI blue in
    # both themes, so the menu is white: the highlight full white and heavier,
    # the rest a softer white (4.8:1 on the blue). Adjust the colours here.
    (
        '<a href="#journey" style="color:#2b2721">The Journey</a>\n'
        '    <a href="#about" style="color:#2b2721">About the Publication</a>\n'
        '    <a href="#about" style="color:#0067b2">Print Edition</a>',
        # the menu's words, in sentence case like the headings they lead to (7 Dec 2026) — adjust them here
        '<a href="#figures" style="color:#dbeaf4">Data visualisations</a>\n'
        '    <a href="#journey" style="color:#dbeaf4">The journey</a>\n'
        '    <a href="#about" style="color:#fff;font-weight:600">About this publication</a>',
    ),
    # the About section's heading, renamed like its menu item (7 Dec 2026) — adjust the words here
    ('>About the Publication</h2>', '>About this publication</h2>'),
    # The figure at the top of every story is its zoom clip, the story's own
    # corner of the mountain. A story that brings its own image (a photo, a
    # map) keeps it, as a captioned figure after the lead — see the next
    # replacement. objectFit is 'contain' for those so they are never cropped.
    (
        "openImg: openStory ? React.createElement('img', {\n"
        "        src: this.placeholderImgs[(openStory.num - 1) % 4],\n"
        "        alt: 'Placeholder story photo',\n"
        "        style: { width: '100%', height: '100%', objectFit: 'cover', display: 'block' }\n"
        "      }) : null,",
        "openImg: openStory ? React.createElement('img', {\n"
        # the clips are filed by the story's own number (storyNum), not by its
        # place on the climb (num, after the renumbering above): renumbering
        # the climb must not refile the artwork
        "        src: 'art/clips/story-' +\n"
        "               String(openStory.storyNum || openStory.num).padStart(2, '0') + '-' +\n"
        "               (document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark') +\n"
        "               '.svg',\n"
        "        alt: 'A zoom on the mountain for story ' + openStory.num,\n"
        "        style: { width: '100%', aspectRatio: '16/9', objectFit: 'cover', display: 'block' },\n"
        "      }) : null,\n"
        "      photoCaption: '',\n"
        "      hasOwnFig: !!(openStory && openStory.image),\n"
        "      ownFigImg: (openStory && openStory.image) ? React.createElement('img', {\n"
        "        src: openStory.image.src,\n"
        "        alt: openStory.image.alt || '',\n"
        "        style: { maxWidth: '100%', maxHeight: '70vh', width: 'auto', height: 'auto', display: 'block' },\n"
        "      }) : null,\n"
        "      ownFigCaption: (openStory && openStory.image && openStory.image.caption) || '',",
    ),
    # The story's own image, after the lead. Written in the export's own
    # styles (frame and caption as above) so the restyles below dress it the
    # same way. Adjust the spacing around it here.
    (
        "{{ lead }}</p>",
        "{{ lead }}</p>\n"
        '        <sc-if value="{{ hasOwnFig }}" hint-placeholder-val="{{ false }}">\n'
        '        <div style="margin:4px 0 30px">\n'
        '          <div style="margin-bottom:8px;overflow:hidden;background:#e6e0d0;'
        'max-height:70vh;display:flex;align-items:center;justify-content:center">\n'
        "            {{ ownFigImg }}\n"
        "          </div>\n"
        "          <div style=\"font:italic 400 13px 'Source Serif 4',Georgia,serif;"
        'color:#7d7666">{{ ownFigCaption }}</div>\n'
        "        </div>\n"
        "        </sc-if>",
    ),
    # The photo frame was locked to 16:9, which pillarboxed portrait images
    # like the Blatten aerial. Let the frame follow the image instead; the
    # max-height keeps a tall photo from pushing the text off the panel.
    (
        '<div style="aspect-ratio:16/9;margin-bottom:8px;overflow:hidden;'
        'background:#e6e0d0">',
        '<div style="margin-bottom:8px;overflow:hidden;background:#e6e0d0;'
        'max-height:70vh;display:flex;align-items:center;justify-content:center">',
    ),
    # caption under the photo
    (
        '<div style="font:italic 400 13px \'Source Serif 4\',Georgia,serif;'
        'color:#7d7666;margin-bottom:26px">Caption placeholder — captions '
        'should tell mini-stories of their own.</div>',
        '<div style="font:italic 400 13px \'Source Serif 4\',Georgia,serif;'
        'color:#7d7666;margin-bottom:26px">{{ photoCaption }}</div>',
    ),
    # Titles on hover only. The bundle passes labelMode='auto' explicitly, so
    # the ?? fallback never fires — the decision itself has to change. 'auto'
    # showed every label whenever 12 or fewer stories matched, which with all
    # 25 markers now drawn meant 25 overlapping titles.
    (
        "const labelsAlways = labelMode === 'always' || "
        "(labelMode === 'auto' && visible.length > 0 && visible.length <= 12);",
        "const labelsAlways = labelMode === 'always';",
    ),
    (
        'font:600 10px Jost,sans-serif;display:flex;align-items:center;justify-content:center;padding:0;box-shadow:0 0 0 2.5px rgba(250,246,236,.85)',
        "font:500 10px 'IBM Plex Mono',ui-monospace,monospace;display:flex;align-items:center;justify-content:center;padding:0;box-shadow:0 0 0 2.5px rgba(255,255,255,.92)",
    ),
    (
        'border:1.5px solid {{ s.markerColor }}',
        'border:1px solid {{ s.markerColor }}',
    ),
    # Filtering highlights instead of hiding: all 25 markers stay on the
    # mountain, the matching thread turns MRI blue and the rest recede. The
    # list below still filters — the mountain shows the whole set, the list
    # shows the selection.
    (
        "const visibleStories = visible.map((s, i) => {",
        "const _matched = new Set(visible.map(v => v.num));\n"
        "    const _filtering = !!activeTag && activeTag !== 'All';\n"
        "    const visibleStories = this.stories.map((s, i) => {\n"
        "      const _hi = _filtering && _matched.has(s.num);\n"
        "      const _dim = _filtering && !_matched.has(s.num);",
    ),
    (
        "markerColor: mc,",
        "markerColor: _hi ? mc : (_dim ? '#e2e2da' : '#15150f'),\n"
        "        zIdx: hoverId === s.id ? 60 : 1,",
    ),
    (
        "dotColor: hoverId === s.id ? '#ffffff' : '#3a3630'",
        "dotColor: hoverId === s.id ? '#ffffff'\n"
        "          : (_hi ? '#0B2740' : (_dim ? '#b3b3aa' : '#15150f'))",
    ),
    (
        "dotBg: hoverId === s.id ? mc : '#fbf9f2'",
        "dotBg: hoverId === s.id ? (_hi ? mc : '#15150f') : (_hi ? mc : '#ffffff')",
    ),
    # the prompt overlay covered a mountain that is now always populated
    ("showPrompt: !activeTag,", "showPrompt: false,"),
    (
        "filterCaption = 'No theme selected yet — the mountain is waiting.';",
        "filterCaption = 'All 25 stories are marked on the mountain. "
        "Choose a theme to highlight a thread.';",
    ),
    (
        "'\\u201D. Other stories remain hidden on the mountain.'",
        "'\\u201D.'",
    ),
    # map frame: 2:1 -> 16:9
    ("aspect-ratio:2/1", "aspect-ratio:16/9"),
    # (the hero is rebuilt whole and moved to the top: see HERO_SECTION)

    # --- the top bar -----------------------------------------------------
    # The bar is the logo's own blue (#0067b2, MRI blue) in both themes, with
    # no vertical padding and no rule under it, so the logo fills it from top
    # to bottom and reads as one band with it. Adjust the logo size here (the
    # phone size is in BRAND_STYLE); the sections' scroll-margin-top follows
    # the bar height.
    (
        'style="height:130px;width:auto;display:block;margin:-12px 0 -48px;'
        'box-shadow:0 2px 10px rgba(43,39,33,.14)">',
        'style="height:76px;width:auto;display:block">\n'
        # past the introduction the bar carries the title (TOP_BAR); the
        # words are the hero's own, filled in by move_hero()
        '    <a href="#intro" data-mri-bar-title="">__BAR_TITLE__</a>',
    ),
    (
        'background:#ffffff;display:flex;justify-content:space-between;'
        'align-items:center;gap:16px;padding:12px clamp(20px,4vw,48px);'
        'border-bottom:1px solid rgba(58,54,48,.25)"',
        'background:#0067b2;display:flex;justify-content:space-between;'
        'align-items:center;gap:16px;padding:0 clamp(20px,4vw,48px)"',
    ),
    # The line under the theme chips that counted the stories and changed on
    # every pick is gone from view. It stays in the page for screen readers,
    # whose announcement (plate.js) reads it back out.
    (
        '<div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px">',
        '<div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:30px">',
    ),
    (
        '<div style="min-height:20px;font:400 13px Jost,sans-serif;color:#7d7666;'
        'margin-bottom:22px">{{ filterCaption }}</div>',
        '<div style="position:absolute;width:1px;height:1px;margin:-1px;padding:0;'
        'overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0">'
        '{{ filterCaption }}</div>',
    ),
    # The journey's heading had 52px above it to clear the hanging logo; it
    # now follows the introduction, under a hairline (BRAND_STYLE).
    (
        'gap:12px;margin-bottom:30px;padding-top:52px"',
        'gap:12px;margin-bottom:26px;padding-top:30px"',
    ),
    (
        '56px;scroll-margin-top:95px;background:',
        '56px;scroll-margin-top:80px;background:',
    ),
    # marker coordinates, restretched onto the taller frame
    (
        "const coords = [[870,115],[895,185],[845,210],[915,250],[800,300],[1100,320],"
        "[605,330],[960,300],[770,345],[480,375],[655,375],[1040,380],[560,410],"
        "[880,390],[720,410],[1130,420],[345,450],[620,450],[990,460],[1160,500],"
        "[180,495],[780,480],[280,505],[430,470],[60,535]];",
        "const coords = [[870,112],[895,176],[845,199],[915,236],[800,282],[1100,300],"
        "[605,309],[960,282],[770,322],[480,350],[655,350],[1040,354],[560,382],"
        "[880,364],[720,382],[1130,391],[345,418],[620,418],[990,428],[1160,465],"
        "[180,460],[780,446],[280,469],[430,437],[60,497]];",
    ),
    # (the old percentage-of-viewBox restretch is now folded into the plate
    #  fallback above, since the plate supplies these positions directly)
    # altitude readout on the story cards
    (
        '<span style="font:500 10.5px Jost,sans-serif;letter-spacing:.1em;'
        'color:#7d7666" data-comment-anchor="e84f3e2f9d-span">~{{ s.elev }} m</span>',
        "",
    ),
    # hide the pull-quote box when the story has no quote (e.g. not yet drafted)
    (
        '<div style="border:1.5px solid #0067b2;background:#e9f0f6;'
        'padding:20px 24px;margin:8px 0 26px">',
        '<sc-if value="{{ hasQuote }}" hint-placeholder-val="{{ true }}">\n'
        '        <div style="border:1.5px solid #0067b2;background:#e9f0f6;'
        'padding:20px 24px;margin:8px 0 26px">',
    ),
    (
        '        </div>\n        <sc-for list="{{ parasB }}"',
        '        </div>\n        </sc-if>\n        <sc-for list="{{ parasB }}"',
    ),
    # The story list becomes a numbered index. The card surface is deleted
    # rather than recoloured — #fcfaf3 was the last warm value, reading beige
    # against the neutral ground — and the same numerals as the mountain
    # tie the list to the map. Tags lose their theme colour: five of the twelve
    # failed AA at this size.
    (
        '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px">\n          <sc-for list="{{ visibleStories }}" as="s" hint-placeholder-count="0">\n            <button sc-camel-on-click="{{ s.onOpen }}" style="cursor:pointer;text-align:left;background:#fcfaf3;border:1px solid rgba(58,54,48,.35);border-radius:6px;padding:12px 14px;display:flex;flex-direction:column;gap:4px" style-hover="border-color:#0067b2">\n              \n              <span style="font:600 16px \'Source Serif 4\',Georgia,serif;color:#2b2721">{{ s.title }}</span>\n              <span style="display:flex;flex-wrap:wrap;gap:6px;font:500 10.5px Jost,sans-serif;letter-spacing:.1em"><sc-for list="{{ s.tagList }}" as="tg" hint-placeholder-count="2"><sc-if value="{{ tg.notFirst }}" hint-placeholder-val="{{ false }}"><span style="color:#a89f8c">·</span></sc-if><span style="color:{{ tg.color }}">{{ tg.name }}</span></sc-for></span>\n            </button>',
        '<div style="border-bottom:1px solid #e6e6e0">\n          <sc-for list="{{ visibleStories }}" as="s" hint-placeholder-count="0">\n            <button sc-camel-on-click="{{ s.onOpen }}" style="cursor:pointer;text-align:left;width:100%;background:transparent;border:0;border-top:1px solid #e6e6e0;border-radius:0;padding:14px 4px;display:grid;grid-template-columns:44px 1fr;gap:14px;align-items:baseline" style-hover="background:#f2f2ee">\n              <span style="font:500 12px \'IBM Plex Mono\',ui-monospace,monospace;color:#9a9a90;font-variant-numeric:tabular-nums">{{ s.numLabel }}</span>\n              <span style="display:flex;flex-direction:column;gap:5px">\n                <span style="font:600 18px/1.3 \'Source Serif 4\',Georgia,serif;color:#15150f">{{ s.title }}</span>\n                <span style="display:flex;flex-wrap:wrap;gap:6px;font:400 10.5px \'IBM Plex Mono\',ui-monospace,monospace;letter-spacing:.07em;color:#5f5f58;text-transform:uppercase"><sc-for list="{{ s.tagList }}" as="tg" hint-placeholder-count="2"><sc-if value="{{ tg.notFirst }}" hint-placeholder-val="{{ false }}"><span>·</span></sc-if><span>{{ tg.name }}</span></sc-for></span>\n              </span>\n            </button>',
    ),
    ("num: s.num,", "num: s.num,\n        numLabel: String(s.num),"),
]

# --- 2a. the introduction ---------------------------------------------------
# The export puts the title in a double-ruled box below the mountain. It is
# rebuilt here without the box and moved to the top of the page, with an empty
# host beside it that embeds.js draws the mountain globe into. The words are
# read out of the export's own hero, so a re-export that rewords it still
# carries through. Styling lives in BRAND_STYLE ([data-mri-hero]).
HERO_RE = re.compile(r'<!-- =+ HERO =+ -->\s*<section id="intro".*?</section>\s*', re.S)
# The standfirst under the title is set here rather than read from the export
# (rewritten 7 Dec 2026). UK spelling throughout the interface, as in the
# stories — adjust the words here.
STANDFIRST = ('Twenty-five stories from a quarter-century of mountain research. Journey from the lowlands '
              'to the highest peaks to discover how our mountains are changing, what we have learned, '
              'and what lies ahead.')
# The page's main title, in sentence case (7 Dec 2026); the export's own is Title Case. Adjust the words here.
HEADLINE = 'Stories from our changing mountains'
HERO_SECTION = """<!-- ============ HERO ============ -->
<section id="intro" data-screen-label="Hero" data-mri-hero="">
  <div data-mri-logo="" role="img" aria-label="Mountain Research Initiative, 25 years"></div>
  <div data-mri-hero-row="">
    <div data-mri-hero-text="">
      <div data-mri-eyebrow="">__EYEBROW__</div>
      <h1>__TITLE__</h1>
      <p>__STANDFIRST__</p>
      <div data-mri-ways="">
        <a href="#figures" data-mri-trends="">Chart the trends</a>
        <a href="#journey" data-mri-ascent="">Begin the ascent</a>
      </div>
    </div>
    <div data-mri-globe=""></div>
  </div>
</section>

"""


def move_hero(doc: str) -> str:
    m = HERO_RE.search(doc)
    if not m:
        sys.exit("Could not find the hero section.")
    old = m.group(0)

    def inner(pattern: str) -> str:
        hit = re.search(pattern, old, re.S)
        if not hit:
            sys.exit(f"Hero changed shape; could not read {pattern!r}.")
        return hit.group(1).strip()

    eyebrow = inner(r'<div style="[^"]*letter-spacing:\.3em[^"]*">(.*?)</div>')
    if inner(r'<h1[^>]*>(.*?)</h1>').lower() != HEADLINE.lower():   # a reworded export title must not be overwritten unseen
        sys.exit("The export's main title is no longer the HEADLINE's words: update HEADLINE.")
    title = HEADLINE
    inner(r'<p[^>]*>(.*?)</p>')                     # the export's own standfirst must still be there
    standfirst = STANDFIRST
    # the button's words only: the export's arrow is dropped
    ascent = re.sub(r'\s*[\u2190-\u21ff]\s*', ' ',
                    inner(r'<a href="#journey"[^>]*>(.*?)</a>')).strip()
    new = (HERO_SECTION.replace('__EYEBROW__', eyebrow).replace('__TITLE__', title)
           .replace('__STANDFIRST__', standfirst).replace('__ASCENT__', ascent))
    doc = doc[:m.start()] + doc[m.end():]
    journey = "<!-- ============ JOURNEY"
    if doc.count(journey) != 1:
        sys.exit(f"Expected one JOURNEY section marker, found {doc.count(journey)}")
    doc = doc.replace(journey, new + journey, 1)
    # the top bar shows the same title once the introduction has scrolled away
    if doc.count('__BAR_TITLE__') != 1:
        sys.exit("Expected one __BAR_TITLE__ slot in the top bar.")
    return doc.replace('__BAR_TITLE__', title, 1)


# --- 2a2. the ascent's host --------------------------------------------------
JOURNEY_RE = re.compile(r'<!-- =+ JOURNEY =+ -->\s*<section id="journey".*?</section>\s*', re.S)
JOURNEY_HOST = """<!-- ============ JOURNEY ============ -->
<section id="journey" data-screen-label="The mountain journey" data-mri-climb=""></section>

"""


# --- 2b. the mountain host --------------------------------------------------
# The export draws its own mountain into this <svg>. We do not use it: plate.js
# generates the artwork at runtime, in the right theme and the right layout.
# The host is therefore emptied at build time rather than drawn over, so the
# file does not carry an artwork nobody sees and no reader can ever be shown
# the wrong mountain if the script fails to run.
MOUNTAIN_HOST_RE = re.compile(
    r'<svg sc-camel-view-box="0 0 1200 600".*?</svg>', re.S
)

UI_RESTYLE = [
    # typography — Jost is Futura-derived and reads period; Inter is neutral
    ("Jost,system-ui,sans-serif", "Inter,system-ui,sans-serif"),
    ("Jost,sans-serif", "Inter,system-ui,sans-serif"),

    # grounds — warm off-white out, near-neutral in
    ("background:#f4efe3", "background:#fafaf8"),
    ("#efe9da", "#f2f2ee"),
    ("#f5f1e6", "#f7f7f4"),
    ("#fbf9f2", "#ffffff"),
    # the map frame stays warm: it is the one surface that belongs to the artwork
    ("#faf6ec", "#f6f2e8"),

    # contrast — #a89f8c was 2.29:1 and #7d7666 3.93:1 on the old ground,
    # both below AA for normal text
    ("#a89f8c", "#5f5f58"),
    ("#8f8878", "#5f5f58"),
    ("#7d7666", "#5f5f58"),

    # geometry — precision is most of what reads as contemporary
    ("border-radius:6px", "border-radius:2px"),
    ("1.5px solid #3a3630", "1px solid #dcdcd4"),
    ("rgba(58,54,48,.35)", "#d4d4cd"),
    ("rgba(58,54,48,.3)", "#e2e2da"),
    ("rgba(58,54,48,.25)", "#e2e2da"),

]

# The webfonts come from this site (fonts/), not from Google: fetching them
# there sent every reader's IP address to Google. fonts/fonts.css holds the
# same rules Google served for Inter, IBM Plex Mono and Jost.
FONT_SHEET = 'fonts/fonts.css'


# --- 6. brand: the register developed in Ascent_25Stories -----------------
#
# Colour derives from the MRI Corporate Identity Guide (Pantone 2935 / #0067B2
# and the secondary navy / teal / green set). The page turns nocturnal: an ink
# ground with light text, the way the plate in Ascent reads.
#
# Like UI_RESTYLE these run only outside the mountain SVG — several of these
# values mean something different inside the artwork.

# --- the two palettes -------------------------------------------------------
#
# Every interface colour is a ROLE, not a value, and each role has a value in
# each theme. The page emits `var(--mri-role)` rather than a literal, so a
# reader can switch between them without the page being rebuilt.
#
# The roles invert rather than lighten. `text` is the page's ink: light on the
# night ground, near-black in daylight. `panel` is the surface that sits on the
# ground: dark in the night theme, white in daylight. That inversion is what
# makes the selected filter chip work in both — its fill is `text` and its label
# is `panel`, so it is a light chip with dark type at night and a dark chip with
# white type in daylight, with no special case.
TOKENS = {
    #  role          dark        light      what it is
    'ground':     ('#061A29', '#fafaf8'),   # the page itself
    'panel':      ('#0B2740', '#ffffff'),   # cards, wells, the story reader
    'frame':      ('#0A2233', '#f6f2e8'),   # surfaces belonging to the artwork
    'line':       ('#12395C', '#dcdcd4'),   # edges, felt more than seen
    'text':       ('#DCE8F1', '#2b2721'),   # body text and headings
    'text-dim':   ('#93A9BC', '#5f5f58'),   # metadata
    'accent':     ('#4FA3D9', '#0067b2'),   # MRI blue, pitched to be readable
    'marker-dim': ('#3E5F7E', '#b3b3aa'),   # a marker that a filter has dimmed
    'contour':    ('#ffffff', '#0A2233'),   # the topographic texture's line
}

# adjust the brand palette here; still used where a build-time literal is
# unavoidable, and it is always the dark value
BRAND = {k.replace('-', '_'): v[0] for k, v in TOKENS.items()}
BRAND['ink'] = TOKENS['ground'][0]
BRAND['ink_soft'] = TOKENS['panel'][0]
BRAND['ink_line'] = TOKENS['line'][0]
BRAND['text_dim'] = TOKENS['text-dim'][0]
BRAND['blue'] = '#0067B2'
BRAND['blue_lit'] = TOKENS['accent'][0]
BRAND['green'] = '#009E60'


# The twelve theme colours, in both themes. The daylight set is the original
# palette, drawn for a light page. The night set is that palette lifted toward
# white until dark type clears 4.8:1 on it — nine of the twelve were below AA
# on the night ground otherwise.
TAG_TOKENS = {
    'glaciers-ice': ('#6d9fb5', '#517686'),   # Glaciers & Ice
    'snow-permafrost': ('#8fb2c4', '#5e7581'),   # Snow & Permafrost
    'water': ('#7096b1', '#33698f'),   # Water
    'climate': ('#c68268', '#b05837'),   # Climate
    'hazards': ('#c4817c', '#a8453e'),   # Hazards
    'ecosystems': ('#799d6a', '#567c46'),   # Ecosystems
    'land-use': ('#9f9175', '#7d6b45'),   # Land Use
    'livelihoods': ('#b28c42', '#896c30'),   # Livelihoods
    'culture': ('#9a8eae', '#7a6a94'),   # Culture
    'governance': ('#81959f', '#55707d'),   # Governance
    'equity': ('#ba8499', '#9c4f6d'),   # Equity
    'knowledge': ('#859679', '#647756'),   # Knowledge
}


def tok(name: str) -> str:
    return f'var(--mri-{name})'


def theme_css() -> str:
    """The two palettes, and the rule that switches between them."""
    everything = list(TOKENS.items()) + [
        ('tag-' + k, v) for k, v in TAG_TOKENS.items()]
    dark = "\n".join(f'    --mri-{k}: {v[0]};' for k, v in everything)
    light = "\n".join(f'    --mri-{k}: {v[1]};' for k, v in everything)
    return (
        "  :root {\n" + dark + "\n  }\n"
        "  :root[data-theme=\"light\"] {\n" + light + "\n  }\n"
    )


BRAND_RESTYLE = [
    # --- typography ------------------------------------------------------
    # Body prose stops being a serif before the blanket rule below turns every
    # remaining Source Serif into Jost — order matters here.
    ("font:400 16px/1.72 'Source Serif 4',Georgia,serif",
     "font:300 16px/1.75 Inter,system-ui,sans-serif"),
    ("font:400 13px/1.6 'Source Serif 4',Georgia,serif",
     "font:300 13px/1.6 Inter,system-ui,sans-serif"),
    # Display face is Jost — the closest free stand-in for MRI's corporate
    # Futura. Substituting real Futura here changes every line break, because
    # its x-height is much smaller; Jost keeps all readers on the same page.
    ("'Source Serif 4',Georgia,serif", "Jost,'Century Gothic',system-ui,sans-serif"),

    # --- grounds ---------------------------------------------------------
    ("background:#fafaf8", "background:" + tok('ground')),
    ("#fafaf8", tok('ground')),
    ("#f2f2ee", tok('panel')),
    ("#f7f7f4", tok('panel')),
    ("#ffffff", tok('panel')),
    # the map frame is the one surface that belongs to the artwork
    ("#f6f2e8", tok('frame')),
    # Warm near-whites used as *surfaces*, not as text: the story cards, the
    # COMPANION VOLUME panel and the story reader itself.
    ("#fcfaf3", tok('panel')),
    ("#e6e0d0", tok('frame')),
    ("#e9f0f6", tok('frame')),

    # --- text ------------------------------------------------------------
    # As text on the night ground #0067B2 is only 3.0:1, so every `color:` use
    # takes the accent role, which is the lit blue at night and true MRI blue
    # in daylight. Fills are written `background:` and keep the brand blue.
    ("color:#0067b2", "color:" + tok('accent')),
    ("#134e7f", tok('accent')),

    ("#15150f", tok('text')),
    ("#5f5f58", tok('text-dim')),
    ("#2b2721", tok('text')),      # headings, nav, footer, inactive chip text
    ("#33302a", tok('text')),
    ("#55503f", tok('text-dim')),  # secondary text and the quieter chip label
    ("#44402f", tok('text-dim')),
    # the *selected* chip's fill; its label is the panel role, so the pair
    # inverts together
    ("#3a3630", tok('text')),

    # --- edges -----------------------------------------------------------
    ("#dcdcd4", tok('line')),
    ("#e2e2da", tok('line')),
    ("#d4d4cd", tok('line')),
    ("#b3b3aa", tok('marker-dim')),
]

BRAND_STYLE = """<style id="mri-brand">
__THEMES__
  /* The page arrives as an unrendered <x-dc> template, raw {{ }} placeholders
     and all, and the component swaps it for the live page in #dc-root a
     moment later. Until then the template must not show: on a fresh visit it
     flashed the story drawer full of {{ open.title }}. Its own <style>s still
     apply while hidden, and the template is removed once the page renders. */
  x-dc { display: none !important; }
  /* Grain and contour overlay the finished page rather than sitting behind it.
     Behind would mean giving every top-level child a stacking context, and the
     bundle positions those itself — safer to lay the texture on top at a low
     enough strength that nothing underneath is harmed. Adjust strength here. */
  body::before, body::after {
    content: ''; position: fixed; inset: -10%;
    pointer-events: none; z-index: 9000;
  }
  body::before {                       /* topographic line motif */
    opacity: .04; mix-blend-mode: soft-light;
    background-image: var(--mri-contour-image);
    background-size: clamp(420px, 45vw, 760px);
  }
  body::after {                        /* film grain */
    opacity: .08; mix-blend-mode: overlay;
    background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='140' height='140'><filter id='g'><feTurbulence type='fractalNoise' baseFrequency='0.8' numOctaves='4' stitchTiles='stitch'/><feColorMatrix type='saturate' values='0'/></filter><rect width='100%25' height='100%25' filter='url(%23g)'/></svg>");
  }

  /* Jost sets tighter than the serif it replaced */
  h1, h2, h3 { letter-spacing: -.022em; }

  ::selection { background: __GREEN__; color: var(--mri-ground); }

  /* The plate is taken full-bleed in plate.js rather than here: the <svg>
     carries an inline width:100% inside an absolutely-positioned wrapper, and
     an inline style always beats a stylesheet rule. */

  /* --- the theme switch ---------------------------------------------------
     A single control, top right, clear of the navigation. It states what it
     will do rather than what is showing, which is the reading people expect
     from a switch. Adjust its size and placement here. */
  #mri-theme {
    /* top and right are set from the navigation's measured box in the script
       below; these are the fallback if that never runs */
    position: fixed; top: 14px; right: 16px; z-index: 9500;
    display: inline-flex; align-items: center; gap: 7px;
    padding: 7px 13px 7px 11px;
    font: 500 12px 'IBM Plex Mono', ui-monospace, monospace;
    letter-spacing: .06em;
    /* it sits on the blue bar, so it is drawn in white in both themes */
    color: #fff; background: transparent;
    border: 1px solid rgba(255, 255, 255, .55); border-radius: 999px;
    cursor: pointer; -webkit-backdrop-filter: blur(6px); backdrop-filter: blur(6px);
  }
  /* --- the introduction --------------------------------------------------
     The publication's title opens the page, unboxed, with the mountain globe
     beside it as context. On a phone there is no globe, and the title and the
     line under it take the room. The markup is HERO_SECTION in
     tools/apply-content.py. Adjust sizes and spacing here. */
  [data-mri-hero] {
    padding: clamp(36px, 5vw, 64px) clamp(16px, 3.5vw, 44px) clamp(32px, 4.5vw, 56px);
    min-height: calc(100vh - var(--mri-bar-h, 60px));   /* the opening has a screen to itself; TOP_BAR measures the bar, 60px is its usual height */
    display: flex; flex-direction: column; justify-content: center;
  }
  [data-mri-hero] > [data-mri-hero-row] { width: 100%; }
  /* MRI's 25-year logo in the corner, straight on the page: white on the dark
     theme, its own two blues on the light one (the official transparent
     versions). It scrolls away with the opening. Adjust its size and place here. */
  [data-mri-hero] { position: relative; }
  [data-mri-logo] {
    position: absolute; top: 12px; left: max(clamp(16px, 3.5vw, 44px), calc((100% - 1240px) / 2));   /* on the title's left edge */
    width: clamp(104px, 9vw, 128px); aspect-ratio: 182.2 / 152.5;
    background: url(images/mri-25-logo-white.svg) left top / contain no-repeat;
  }
  :root[data-theme="light"] [data-mri-logo] { background-image: url(images/mri-25-logo-blue.svg); }
  /* The same logo again beside "About this publication", about as tall as the
     text; on a phone it stands under it. Adjust its size here. */
  [data-mri-logo-end] {
    flex: 0 0 168px; aspect-ratio: 182.2 / 152.5;
    background: url(images/mri-25-logo-white.svg) left top / contain no-repeat;
  }
  :root[data-theme="light"] [data-mri-logo-end] { background-image: url(images/mri-25-logo-blue.svg); }
  #about > div { justify-content: space-between; }       /* the logo on the section's right edge */
  [data-mri-ways] { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 28px; }   /* adjust the gap between the two buttons */
  [data-mri-hero-row] {
    max-width: 1240px; margin: 0 auto;
    display: flex; align-items: center; justify-content: space-between;
    gap: clamp(28px, 5vw, 80px);
  }
  [data-mri-hero-text] { flex: 1 1 0; min-width: 0; max-width: 720px; }
  [data-mri-eyebrow] {
    font: 500 12px Inter, system-ui, sans-serif; letter-spacing: .3em;
    color: var(--mri-accent); margin-bottom: 18px;
  }
  [data-mri-hero] h1 {                                   /* adjust title size here */
    margin: 0; color: var(--mri-text); text-wrap: balance;
    font: 700 clamp(34px, 5vw, 60px)/1.08 Jost, 'Century Gothic', system-ui, sans-serif;
  }
  [data-mri-hero] p {
    margin: 20px 0 0; max-width: 34em; color: var(--mri-text-dim); text-wrap: pretty;
    font: 400 clamp(16px, 1.7vw, 19px)/1.6 Jost, 'Century Gothic', system-ui, sans-serif;
  }
  /* the two ways in: the data visualisations, then the journey; one style for both */
  [data-mri-trends], [data-mri-ascent] {
    display: inline-block;
    font: 500 13.5px Inter, system-ui, sans-serif; letter-spacing: .12em;
    color: var(--mri-accent); border: 1.5px solid var(--mri-accent);
    border-radius: 999px; padding: 11px 24px;
  }
  [data-mri-trends]:hover, [data-mri-ascent]:hover {            /* adjust the buttons' hover colour here */
    color: #fff; background: #0067b2; border-color: #0067b2; text-decoration: none;
  }
  [data-mri-globe] { flex: 0 0 clamp(240px, 27.5vw, 395px); min-width: 0; }   /* adjust globe size here */
  [data-mri-globe] .mtg { font-family: Inter, system-ui, sans-serif; }
  [data-mri-globe] .mtg-key { font-size: 12px; margin-top: 12px; }
  @media (max-width: 760px) {                            /* the globe's width in embeds.js (FIGURES) goes with this one */
    [data-mri-globe] { display: none; }
    [data-mri-hero] { box-sizing: border-box; min-height: calc(100vh - var(--mri-bar-h, 60px)); min-height: calc(100svh - var(--mri-bar-h, 60px)); }
    [data-mri-eyebrow] { letter-spacing: min(.18em, .45vw); }           /* one line on a phone */
    [data-mri-hero] h1 { font-size: clamp(42px, 14vw, 76px); line-height: 1.03; }   /* adjust the phone title size here */
    [data-mri-hero] p { margin-top: 24px; font-size: clamp(19px, 5.4vw, 26px); line-height: 1.5; }   /* adjust the phone subtitle size here */
    [data-mri-ways] { margin-top: 32px; gap: 10px; }
    [data-mri-trends], [data-mri-ascent] { padding: 11px 15px; letter-spacing: .07em; }   /* side by side on a phone; adjust here */
  }
  @media (max-width: 760px), (max-height: 600px) {        /* where the two could meet, the logo stands above the title instead of over it */
    [data-mri-hero] { padding-top: 12px; }
    [data-mri-logo] { position: static; flex: none; }
    [data-mri-hero] > [data-mri-hero-row] { margin-top: auto; margin-bottom: auto; padding-top: 22px; }
  }

  /* --- the top bar ------------------------------------------------------
     Past the introduction the bar carries the publication's title beside
     the logo, where there is room for it beside the menu. Scrolling down
     slides the bar (and the theme switch over its corner) out of the way;
     any scroll up brings it back. The script is TOP_BAR in
     tools/apply-content.py. Adjust the title type, timing and breakpoint
     here. */
  header[data-screen-label="Top bar"] { transition: transform .3s ease; }
  header[data-screen-label="Top bar"] > div:first-child { min-width: 0; }
  /* on wider screens the bar stays on throughout (26 Nov 2026); on a phone it
     slides away on the way down again (28 Nov 2026), and the climb's pinned
     line goes with it (ascent.css). Adjust the breakpoint here. */
  #mri-theme { transition: transform .3s ease; }
  @media (max-width: 959px) {
    html[data-mri-bar="hidden"] header[data-screen-label="Top bar"] { transform: translateY(-100%); }
    html[data-mri-bar="hidden"] #mri-theme { transform: translateY(calc(-1 * var(--mri-bar-h, 60px))); }
  }
  [data-mri-bar-title] {
    display: none; min-width: 0;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    font: 600 17px/1.2 Jost, 'Century Gothic', system-ui, sans-serif;
    letter-spacing: -.01em; color: #fff; margin-left: 6px;
    opacity: 0; visibility: hidden; transform: translateY(4px);
    transition: opacity .25s ease, transform .25s ease, visibility 0s linear .25s;
  }
  [data-mri-bar-title]:hover {
    color: #fff; text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 4px;
  }
  html[data-mri-past-intro] [data-mri-bar-title] {
    opacity: 1; visibility: visible; transform: none;
    transition: opacity .25s ease, transform .25s ease;
  }
  @media (min-width: 1000px) {                           /* where the title fits beside the menu */
    [data-mri-bar-title] { display: block; }
    header[data-screen-label="Top bar"] nav { flex-shrink: 0; }
  }
  @media (prefers-reduced-motion: reduce) {
    header[data-screen-label="Top bar"], #mri-theme, [data-mri-bar-title] { transition: none; }
  }

  /* the journey follows the figures, under a hairline */
  #journey { border-top: 1px solid var(--mri-line); }

  /* live figures among the summary figures: interface text in the page's
     sans, like the switcher chips above them */
  [data-mri-timeline] .mtl { --mtl-font: Inter, system-ui, sans-serif; }
  /* the timeline's own range switch sits under the figure chips, so it is a
     size smaller and reads as part of the figure. Adjust it here. */
  [data-mri-timeline] .mtl-chip { font-size: 12px; padding: 5px 11px; }
  /* the observatories dot map gets the same treatment as the timeline */
  [data-mri-observatories] .mob { --mob-font: Inter, system-ui, sans-serif; }
  [data-mri-observatories] .mob-chip { font-size: 12px; padding: 5px 11px; }
  /* and so does the populations & hazards map */
  [data-mri-hazards] .mhz { --mhz-font: Inter, system-ui, sans-serif; }
  [data-mri-hazards] .mhz-chip { font-size: 12px; padding: 5px 11px; }
  /* and the glacier mass-change chart */
  [data-mri-glaciers] .mgl { --mgl-font: Inter, system-ui, sans-serif; }
  [data-mri-glaciers] .mgl-chip { font-size: 12px; padding: 5px 11px; }

  /* the navigation is right-aligned, so it has to yield the corner */
  header nav { padding-right: 104px; }
  @media (max-width: 720px) { header nav { padding-right: 46px; } }

  #mri-theme:hover { border-color: #fff; background: rgba(255, 255, 255, .12); }
  #mri-theme:focus-visible { outline: 2px solid #fff; outline-offset: 2px; }
  /* focus on the blue bar: a white ring the browser's own blue would lose */
  header[data-screen-label="Top bar"] a:focus-visible { outline: 2px solid #fff; outline-offset: 3px; }
  #mri-theme svg { width: 14px; height: 14px; display: block; fill: currentColor; }
  #mri-theme .mri-theme-label { display: inline-block; }
  @media (max-width: 720px) {
    /* on a phone the label would crowd the logo; the icon carries it. Its place
       is fixed here rather than measured: a measurement taken while the page is
       still settling (fonts, a rotation) could park it on top of the menu.
       The menu's padding-right keeps this corner free. Adjust it here. */
    #mri-theme { padding: 8px; gap: 0; top: 14px !important; right: 16px !important; }
    #mri-theme .mri-theme-label { display: none; }

    /* a smaller mark on a phone, so the bar stays short; !important because
       the desktop size is inline on the element. Adjust it here. */
    header img { height: 60px !important; }
  }

  /* --- layout A: a quieter frame (26 Nov 2026) ----------------------------
     From the layout mockups: no logo, no title in the bar, a bar in the
     page's own colour with three equal links, and more room between the
     sections. The bar's markup is the export's; these override its inline
     styles, hence !important. Adjust the frame here. */
  header[data-screen-label="Top bar"] {
    background: color-mix(in srgb, var(--mri-ground) 86%, transparent) !important;   /* adjust bar tint here */
    -webkit-backdrop-filter: blur(8px); backdrop-filter: blur(8px);
    justify-content: flex-end !important; min-height: 60px;
  }
  header[data-screen-label="Top bar"] > div:first-child { display: none !important; }   /* the logo, and the title beside it */
  header[data-screen-label="Top bar"] nav { font: 400 15px Jost, 'Century Gothic', system-ui, sans-serif !important; column-gap: 28px !important; }
  header[data-screen-label="Top bar"] nav a { color: var(--mri-text-dim) !important; font-weight: 400 !important; }
  header[data-screen-label="Top bar"] nav a:hover { color: var(--mri-text) !important; text-decoration: none; }
  header[data-screen-label="Top bar"] a:focus-visible, #mri-theme:focus-visible { outline: 2px solid var(--mri-accent) !important; }
  #mri-theme { color: var(--mri-text-dim); border-color: var(--mri-line); }
  #mri-theme:hover { color: var(--mri-text); border-color: var(--mri-text-dim); background: transparent; }
  #about { padding-top: clamp(96px, 12vw, 160px) !important; padding-bottom: clamp(96px, 12vw, 160px) !important; }   /* adjust section spacing here */
</style>"""


def brand_style() -> str:
    contour = (
        "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' "
        "width='600' height='600' viewBox='0 0 600 600'><g fill='none' stroke='%s' "
        "stroke-width='1.1'>"
        "<path d='M-50 120 C 90 60, 200 190, 320 130 S 560 60, 660 140'/>"
        "<path d='M-50 170 C 90 110, 200 240, 320 180 S 560 110, 660 190'/>"
        "<path d='M-50 220 C 90 160, 200 290, 320 230 S 560 160, 660 240'/>"
        "<path d='M-50 290 C 100 230, 210 360, 330 300 S 570 235, 660 315'/>"
        "<path d='M-50 345 C 100 285, 210 415, 330 355 S 570 290, 660 370'/>"
        "<path d='M-50 425 C 110 370, 220 495, 340 440 S 580 375, 660 455'/>"
        "<path d='M-50 480 C 110 425, 220 550, 340 495 S 580 430, 660 510'/></g></svg>\")"
    )
    themes = theme_css()
    # the contour texture needs a light line at night and a dark one in daylight
    themes = themes.replace(
        f'    --mri-contour: {TOKENS["contour"][0]};',
        f'    --mri-contour: {TOKENS["contour"][0]};\n'
        f'    --mri-contour-image: {contour % "%23ffffff"};')
    themes = themes.replace(
        f'    --mri-contour: {TOKENS["contour"][1]};',
        f'    --mri-contour: {TOKENS["contour"][1]};\n'
        f'    --mri-contour-image: {contour % "%230A2233"};')
    return (BRAND_STYLE
            .replace('__THEMES__', themes)
            .replace('__GREEN__', BRAND['green']))



def asset(name: str, also=()) -> str:
    """A <script> tag whose URL changes when the file does.

    index.html, stories-data.js, plate.js and motion.js are separate requests,
    and a browser will happily pair a fresh index.html with a cached copy of
    the others — locally that shows up as edits that appear to do nothing, and
    on GitHub Pages it would serve readers a stale script against new markup.
    Hashing the contents into the query string makes that impossible.

    `also` lists files or folders the script loads by itself (embeds.js and
    the figures/ folders): they go into the same hash, and the script passes
    its tag on to them.
    """
    f = ROOT / name
    tag = ""
    if f.exists():
        import hashlib
        h = hashlib.sha1(f.read_bytes())
        for extra in also:
            p = ROOT / extra
            for q in (sorted(p.rglob('*')) if p.is_dir() else [p]):
                if q.is_file() and not q.name.startswith('.'):
                    h.update(q.relative_to(ROOT).as_posix().encode())
                    h.update(q.read_bytes())
        tag = "?v=" + h.hexdigest()[:10]
    return f'<script src="{name}{tag}"></script>'


def font_link() -> str:
    """The stylesheet link for the webfonts, tagged like asset() so a change to
    the folder reaches readers."""
    import hashlib
    h = hashlib.sha1()
    for q in sorted((ROOT / FONT_SHEET).parent.glob('*')):
        if q.is_file() and not q.name.startswith('.'):
            h.update(q.name.encode())
            h.update(q.read_bytes())
    return f'<link rel="stylesheet" href="{FONT_SHEET}?v={h.hexdigest()[:10]}">'


ARROW_STYLE = "cursor:pointer;width:38px;height:38px;border-radius:50%;border:1.5px solid var(--mri-accent);background:transparent;font:400 16px Jost,sans-serif;color:var(--mri-accent);display:flex;align-items:center;justify-content:center;padding:0"
ARROW_HOVER = "background:var(--mri-accent);color:var(--mri-panel)"

REPLACEMENTS = [
    (o.replace('__ARROW__', ARROW_STYLE).replace('__HOVER__', ARROW_HOVER),
     n.replace('__ARROW__', ARROW_STYLE).replace('__HOVER__', ARROW_HOVER))
    for o, n in REPLACEMENTS
]


def restyle_ui(doc: str, rules=UI_RESTYLE) -> str:
    """Apply an interface restyle to the page.

    This used to skip the mountain SVG, because several colours meant one
    thing inside the artwork and another outside it. The host ships empty now
    and the artwork is generated at runtime, so there is nothing to protect."""
    for old, new in rules:
        doc = doc.replace(old, new)
    return doc


def patch_template(doc: str) -> str:
    if MARKER in doc:
        print("Already wired — nothing to do.")
        return doc

    if MERGE_ANCHOR not in doc:
        sys.exit("Could not find the constructor anchor; bundle layout changed.")
    doc = doc.replace(MERGE_ANCHOR, MERGE_CODE + MERGE_ANCHOR, 1)

    if RENDER_ANCHOR not in doc:
        sys.exit("Could not find the renderVals anchor; bundle layout changed.")
    doc = doc.replace(RENDER_ANCHOR, RENDER_CODE + RENDER_ANCHOR, 1)

    for old, new in REPLACEMENTS:
        if doc.count(old) != 1:
            sys.exit(f"Expected exactly one occurrence of:\n  {old[:70]}...\n"
                     f"found {doc.count(old)}")
        doc = doc.replace(old, new, 1)

    # pull quote in the "MOUNTAIN SNAPSHOT" box
    quote_re = re.compile(
        r'(MOUNTAIN SNAPSHOT</div>\s*<div style="font:italic 600 18px/1\.5[^"]*">)(.*?)(</div>)',
        re.S,
    )
    doc, n = quote_re.subn(r'\1{{ quote }}\3', doc, count=1)
    if n != 1:
        sys.exit("Could not find the pull-quote block.")

    # The mountain host is shipped EMPTY. The artwork is generated by plate.js
    # at runtime, and until this the export still carried the old five-peak
    # watercolour underneath it — invisible, immediately overwritten, and the
    # wrong mountain to fall back on if the script ever failed to run. The tag
    # is marked so plate.js can find it by role rather than by a viewBox that
    # no longer describes anything.
    doc, n = MOUNTAIN_HOST_RE.subn(
        '<svg data-mri-plate="" sc-camel-preserve-aspect-ratio="xMidYMid slice" '
        'style="position:absolute;inset:0;width:100%;height:100%;display:block">'
        '</svg>', doc, count=1)
    if n != 1:
        sys.exit("Could not find the mountain <svg> to empty.")

    # The altitude axis down the right-hand side. It is drawn in HTML beside
    # the plate rather than inside it, so emptying the host does not remove it
    # — and its readings came from the export's own invented elevations.
    scale_re = re.compile(
        r'\s*<sc-if value="\{\{ showScale \}\}".*?</sc-if>', re.S
    )
    doc, n = scale_re.subn("", doc, count=1)
    if n != 1:
        sys.exit("Could not find the elevation scale block.")

    # the title opens the page
    doc = move_hero(doc)

    # the figures section, right after the introduction and ahead of the journey
    journey = "<!-- ============ JOURNEY"
    if doc.count(journey) != 1:
        sys.exit(f"Expected one JOURNEY section marker, found {doc.count(journey)}")
    doc = doc.replace(journey, FIGURES_SECTION + journey, 1)

    if not PRINT_EDITION:
        doc, n = PRINT_CARD_RE.subn(END_LOGO, doc)
        if n != 1 or doc.count(ABOUT_TEXT_OLD) != 1:
            sys.exit("Could not find the print edition card to replace.")
        doc = doc.replace(ABOUT_TEXT_OLD, ABOUT_TEXT_ALONE, 1)

    # the paper texture tiled behind the journey section — the single
    # strongest source of the "aged paper" reading
    texture = ('background:linear-gradient(rgba(244,239,227,.2),rgba(244,239,227,.2)),'
               'url(&quot;b4252c89-0b9b-4a32-90ff-59fd6e3e3de8&quot;) #f4efe3;'
               'background-size:auto,1000px auto')
    if doc.count(texture) != 1:
        sys.exit(f"Expected one tiled paper texture, found {doc.count(texture)}")
    doc = doc.replace(texture, 'background:#fafaf8', 1)

    doc = restyle_ui(doc)
    # then the brand pass, on top of the neutral one
    doc = restyle_ui(doc, BRAND_RESTYLE)

    # "About this publication": the export's one paragraph gives way to an
    # empty host; about.js draws MRI's text (about-data.js) and the Credits
    # link into it (9 Dec 2026)
    doc, n = ABOUT_PARA_RE.subn(ABOUT_HOST, doc, count=1)
    if n != 1:
        sys.exit("Could not find the About paragraph to replace.")

    # The Mountain Journey is the ascent now: one climb through all 25
    # stories, drawn by ascent.js into an empty host. The export's section
    # (theme chips, the plate with its hotspots, the list of titles) goes.
    doc, n = JOURNEY_RE.subn(JOURNEY_HOST, doc, count=1)
    if n != 1:
        sys.exit("Could not find the JOURNEY section to replace.")

    # the footer keeps only the copyright line
    credits = 'Partners &amp; credits placeholder \u00b7 '
    if doc.count(credits) != 1:
        sys.exit("Expected one credits placeholder in the footer.")
    doc = doc.replace(credits, '', 1)

    # the export's own hint to open a connection to Google Fonts; the fonts
    # come from this site now (see FONT_SHEET)
    hint = '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
    if doc.count(hint) != 1:
        sys.exit(f"Expected one Google Fonts preconnect hint, found {doc.count(hint)}")
    doc = doc.replace(hint, '', 1)

    # load the content files before the component runs
    head = re.search(r"<head[^>]*>", doc)
    if not head:
        sys.exit("No <head> in template.")
    i = head.end()
    doc = (doc[:i]
           + f'<title>{PAGE_TITLE}</title>'
           + THEME_BOOT
           + font_link()
           + brand_style()
           + asset('stories-data.js')
           + asset('figures-data.js')
           # GSAP is vendored rather than pulled from a CDN: this publication
           # has to keep working long after any CDN we picked today.
           + asset('vendor/gsap.min.js')
           + asset('vendor/Flip.min.js')
           + asset('vendor/ScrollTrigger.min.js')
           # the ascent draws the Mountain Journey (plate.js and motion.js
           # drew the old one); its tag also covers what it loads itself
           + asset('ascent.js', also=('ascent.css', 'art/route.json', 'art/range-dark-bare.svg',
                                      'art/range-light-bare.svg', 'art/stations.json'))
           + asset('figures/figure-thumbs.js')
           + asset('figcards.js', also=('figcards.css',))
           # the About text and the Credits pop-up (about.js draws both)
           + asset('about-data.js')
           + asset('about.js', also=('about.css',))
           # embeds.js loads the two live figures itself, after the page has
           # drawn; its tag also covers their folders (see asset())
           + asset('embeds.js', also=('figures/globe', 'figures/timeline', 'figures/observatories', 'figures/hazards', 'figures/glaciers'))
           + THEME_TOGGLE
           + TOP_BAR
           + doc[i:])

    return doc


# --- 8. the theme, and the control that switches it -------------------------
#
# The chosen theme is written onto <html> by a script that runs BEFORE anything
# paints, so a reader who prefers daylight never sees the night page flash
# first. It reads a remembered choice, and falls back to what the reader's
# system already asks for.
THEME_BOOT = """<script>
(function () {
  var KEY = 'mri25-theme';
  var saved = null;
  try { saved = localStorage.getItem(KEY); } catch (e) {}
  var system = window.matchMedia &&
               window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', saved || system);
})();
</script>"""

# The control itself. It is added to <body> rather than into the navigation, so
# a re-export cannot lose it and the menu stays uncluttered.
THEME_TOGGLE = """<script>
(function () {
  var KEY = 'mri25-theme';
  var SUN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 17a5 5 0 1 1 0-10 5 5 0 0 1 0 10zm0-13.2a1 1 0 0 1-1-1V1.4a1 1 0 1 1 2 0v1.4a1 1 0 0 1-1 1zm0 18.8a1 1 0 0 1-1-1v-1.4a1 1 0 1 1 2 0v1.4a1 1 0 0 1-1 1zM3.8 12a1 1 0 0 1-1 1H1.4a1 1 0 1 1 0-2h1.4a1 1 0 0 1 1 1zm18.8 0a1 1 0 0 1-1 1h-1.4a1 1 0 1 1 0-2h1.4a1 1 0 0 1 1 1zM5.6 5.6a1 1 0 0 1-1.4 0l-1-1a1 1 0 0 1 1.4-1.4l1 1a1 1 0 0 1 0 1.4zm14.2 14.2a1 1 0 0 1-1.4 0l-1-1a1 1 0 0 1 1.4-1.4l1 1a1 1 0 0 1 0 1.4zM4.2 19.8a1 1 0 0 1 0-1.4l1-1a1 1 0 0 1 1.4 1.4l-1 1a1 1 0 0 1-1.4 0zM18.4 5.6a1 1 0 0 1 0-1.4l1-1a1 1 0 0 1 1.4 1.4l-1 1a1 1 0 0 1-1.4 0z"/></svg>';
  var MOON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 13.3A9 9 0 1 1 10.7 3a7 7 0 0 0 10.3 10.3z"/></svg>';

  function build() {
    if (document.getElementById('mri-theme')) return true;
    if (!document.body) return false;
    var b = document.createElement('button');
    b.id = 'mri-theme';
    b.type = 'button';
    document.body.appendChild(b);
    paint(b);
    watchReader(b);
    /* measure again once the menu has been drawn and its font has arrived, and
       after every resize once the new layout has settled */
    var tries = 0;
    (function settle() { if (!align(b) && ++tries < 100) setTimeout(settle, 100); })();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { align(b); });
    window.addEventListener('resize', function () { align(b); requestAnimationFrame(function () { align(b); }); });
    b.addEventListener('click', function () {
      var now = document.documentElement.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
      document.documentElement.setAttribute('data-theme', now);
      try { localStorage.setItem(KEY, now); } catch (e) {}
      paint(b);
      align(b);
      window.dispatchEvent(new CustomEvent('mri-theme', { detail: now }));
    });
    return true;
  }

  /* Sit on the menu's line. The header's height changes with the viewport and
     the menu wraps on narrow screens, so this is measured rather than guessed:
     the control is centred on the navigation and its right edge is brought to
     the navigation's own, which is what puts it in the page's margin instead
     of hard against the window. */
  function align(b) {
    var nav = document.querySelector('header nav');
    if (!nav) return false;
    var n = nav.getBoundingClientRect(), r = b.getBoundingClientRect();
    if (!n.height || !r.height) return false;
    /* measure where the menu sits at rest, even while the bar is slid away */
    var hdr = nav.closest('header'), shift = 0;
    if (hdr && window.DOMMatrix) {
      var tf = getComputedStyle(hdr).transform;
      if (tf && tf !== 'none') shift = new DOMMatrix(tf).m42;
    }
    var top = n.top - shift + (n.height - r.height) / 2;
    b.style.top = Math.max(6, Math.round(top)) + 'px';
    b.style.right = Math.max(10, Math.round(window.innerWidth - n.right)) + 'px';
    return true;
  }

  /* The story reader is a full-height panel over the page. The switch would
     float on top of it, offering a choice about a page the reader can no
     longer see — so it stands down while a story is open, and comes back when
     the story closes. The overlay only exists in the DOM while open, which is
     what this watches for. */
  function watchReader(b) {
    function apply() {
      var open = !!document.querySelector('[data-screen-label="Story overlay"]');
      b.style.display = open ? 'none' : '';
    }
    apply();
    new MutationObserver(apply).observe(document.body,
      { childList: true, subtree: true });
  }

  function paint(b) {
    var light = document.documentElement.getAttribute('data-theme') === 'light';
    /* the control names what it will do, not what is showing */
    b.innerHTML = (light ? MOON : SUN) +
      '<span class="mri-theme-label">' + (light ? 'Dark' : 'Light') + '</span>';
    b.setAttribute('aria-label', 'Switch to ' + (light ? 'dark' : 'light') + ' mode');
  }

  if (!build()) {
    var t0 = Date.now();
    (function retry() {
      if (build() || Date.now() - t0 > 20000) return;
      setTimeout(retry, 60);
    })();
  }
})();
</script>"""


# --- 8b. the top bar ---------------------------------------------------------
# Past the introduction the bar carries the publication's title beside the
# logo; on a phone, while the reader scrolls down it slides out of the way, and
# any scroll up brings it back (wider screens keep it on: BRAND_STYLE). The state is written onto <html> (data-mri-past-intro,
# data-mri-bar) where the page's own re-renders cannot reset it; the look is
# in BRAND_STYLE. A reader who prefers reduced motion keeps a bar that stays.
TOP_BAR = """<script>
(function () {
  var TOL = 8;      // px of travel before the bar answers a change of direction; adjust here
  var root = document.documentElement;
  var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var lastY = 0, queued = false;

  function bar() { return document.querySelector('header[data-screen-label="Top bar"]'); }
  function flag(name, on, value) {
    if (on) root.setAttribute(name, value || '');
    else root.removeAttribute(name);
  }

  function update() {
    queued = false;
    var b = bar();
    if (!b || !b.offsetHeight) return;      /* not drawn yet: a height of 0 made the opening screen 60px too tall for a moment */
    var bh = b.offsetHeight, y = Math.max(0, window.scrollY);
    root.style.setProperty('--mri-bar-h', bh + 'px');
    /* past the introduction: its title has gone up under the bar */
    var h1 = document.querySelector('#intro h1');
    var past = !!h1 && h1.getBoundingClientRect().bottom < bh;
    flag('data-mri-past-intro', past);
    if (!past || still) { flag('data-mri-bar', false); lastY = y; return; }
    if (Math.abs(y - lastY) < TOL) return;
    flag('data-mri-bar', y > lastY, 'hidden');
    lastY = y;
  }
  function queue() {
    if (!queued) { queued = true; requestAnimationFrame(update); }
  }

  window.addEventListener('scroll', queue, { passive: true });
  window.addEventListener('resize', queue);
  /* measure the bar as soon as the page has drawn it, not only on the first
     scroll: until then the opening screen counts a guessed bar height, and
     everything below it moved when the real one arrived */
  var tries = 0;
  (function settle() {
    var b = bar();
    if (b && b.offsetHeight) update();
    else if (++tries < 100) setTimeout(settle, 100);
  })();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(queue);
  /* a keyboard reader tabbing into the menu always finds it on screen */
  document.addEventListener('focusin', function (e) {
    var b = bar(), t = document.getElementById('mri-theme');
    if ((b && b.contains(e.target)) || (t && t.contains(e.target))) flag('data-mri-bar', false);
  });
  /* the bar back on screen, as after a scroll up: for a jump the page makes
     itself (ascent.js), which is not the reader scrolling down */
  function show() { lastY = Math.max(0, window.scrollY); flag('data-mri-bar', false); }
  window.MRI_BAR = { update: update, show: show };   // show() for the climb, update() for the console
})();
</script>"""


# --- 7. the bundler's own splash -------------------------------------------
# The export ships a full-screen holding screen that shows while the page
# unpacks: a cream background and a little drawn mountain. That mountain was
# from the original artwork, and on reload it flashed and vanished a beat
# before the real one arrived — two mountains in a second.
#
# These act on the OUTER document rather than the bundled template, so they
# run separately from the replacements above.

SPLASH_FIXES = [
    # the icon goes; the cover stays, so there is no flash of bare page
    (
        '<div id="__bundler_thumbnail"><svg xmlns="http://www.w3.org/2000/svg" '
        'viewBox="0 0 100 100"><rect width="100" height="100" fill="#d7e5ee"></rect>'
        '<polygon points="15,72 30,50 42,25 50,12 58,25 65,40 72,50 85,72" '
        'fill="#e7e0cd" stroke="#3a3630" stroke-width="1.2"></polygon>'
        '<polygon points="42,25 50,12 58,25 53,32 47,32" fill="#fbf9f2" '
        'stroke="#3a3630" stroke-width="1"></polygon></svg></div>',
        '<div id="__bundler_thumbnail"></div>',
    ),
    # The holding screen takes the page's own ground. It has to know the
    # theme before anything paints, and it lives in the OUTER document — which
    # the template's own boot script never reaches — so the same script is
    # planted here too, and the colours are variables like everywhere else.
    (
        'body { background: #faf9f5;',
        'body { background: var(--mri-ground);',
    ),
    (
        '#__bundler_thumbnail { position: fixed; inset: 0; width: 100%; '
        'height: 100%; display: flex; align-items: center; justify-content: '
        'center; background: #faf9f5; z-index: 9999; }',
        '#__bundler_thumbnail { position: fixed; inset: 0; width: 100%; '
        'height: 100%; background: var(--mri-ground); z-index: 9999; }',
    ),
    # the "Unpacking..." pill, restyled to sit on that ground rather than
    # glare off it
    (
        'color: #666; background: #fff;',
        'color: var(--mri-text-dim); background: var(--mri-panel);',
    ),
    # the outer document gets the palette and the same pre-paint theme script
    (
        '<style>\n    * { margin: 0; padding: 0; box-sizing: border-box; }',
        '__OUTER_THEME__<style>\n    * { margin: 0; padding: 0; box-sizing: border-box; }',
    ),
]


def fix_splash(html: str) -> str:
    """Quiet the bundler's holding screen. Missing pieces are not fatal: a
    future export may word them differently, and the page still works."""
    outer = THEME_BOOT + '<style id="mri-theme-outer">\n' + theme_css() + '</style>'
    for old, new in SPLASH_FIXES:
        new = new.replace('__OUTER_THEME__', outer)
        if old in html:
            html = html.replace(old, new, 1)
        else:
            print(f"  note: splash fragment not found, skipped: {old[:44]}...")
    return html


# --- 9. what the export ships and the page never uses -----------------------
# Leftovers of the original design made up 94 % of index.html: four
# placeholder photographs held in `placeholderImgs`, which no code reads any
# more; the Source Serif 4 webfonts, which no rule has asked for since the
# brand pass; and the paper texture that pass took off the page. Every visitor
# downloaded all of it, 4 MB on the wire, before the page showed.
PLACEHOLDERS_RE = re.compile(r'this\.placeholderImgs = \[.*?\];', re.S)
SERIF_FACE_RE = re.compile(r'@font-face\s*\{[^}]*Source Serif 4[^}]*\}\s*')
MANIFEST_RE = re.compile(
    r'(<script type="__bundler/manifest"[^>]*>)(.*?)(</script>)', re.S
)
EXT_RE = re.compile(
    r'(<script type="__bundler/ext_resources"[^>]*>)(.*?)(</script>)', re.S
)


def drop_unused(doc: str) -> str:
    """Empty the placeholder photographs and remove the unused serif faces.

    Stops if either turns out to be in use: a future export may well read
    them again. The files themselves leave the bundle in forget_unused()."""
    doc, n = PLACEHOLDERS_RE.subn('this.placeholderImgs = [];', doc, count=1)
    if n != 1:
        sys.exit("Could not find the placeholder photographs to empty.")
    if doc.count('placeholderImgs') != 1:
        sys.exit("placeholderImgs is read somewhere: those photographs are in use after all.")

    doc = SERIF_FACE_RE.sub('', doc)
    if 'Source Serif' in doc:
        sys.exit("Source Serif 4 is still named in the page: its font files are in use after all.")
    return doc


def edit_manifest(html: str, change) -> str:
    """Run `change` over the bundle's asset list (id -> mime, compressed, data)."""
    m = MANIFEST_RE.search(html)
    if not m:
        sys.exit("No __bundler/manifest block found in index.html.")
    assets = json.loads(m.group(2))
    change(assets)
    return (html[: m.start(2)] + "\n" + json.dumps(assets, separators=(',', ':'))
            + "\n  " + html[m.end(2):])


def forget_unused(html: str, doc: str) -> str:
    """Take out of the bundle every file that neither the page nor the list of
    outside scripts (React) names any more."""
    ext = EXT_RE.search(html)
    named = doc + (ext.group(2) if ext else '')

    def change(assets):
        for u in [u for u in assets if u not in named]:
            del assets[u]

    return edit_manifest(html, change)


# --- 10. the page's name ----------------------------------------------------
# The export calls itself "Bundled Page", and the page it unpacks had no title
# at all: the tab, bookmarks, history and screen readers had nothing to show.
PAGE_TITLE = "Stories from our changing mountains | MRI 25th anniversary"   # adjust the browser-tab title here
if set('<>&') & set(PAGE_TITLE):
    sys.exit("PAGE_TITLE goes into the markup as it is: write it without <, > or &.")


def name_page(html: str) -> str:
    """The outer document's title, shown while the page unpacks. The page
    itself gets the same one in patch_template()."""
    old = '<title>Bundled Page</title>'
    if old not in html:
        print("  note: the export's own <title> was not found, skipped.")
        return html
    return html.replace(old, f'<title>{PAGE_TITLE}</title>', 1)


def unpack_scripts(html: str) -> str:
    """Store the packed scripts (React and the page's own runtime) as they are,
    not gzipped.

    The bundler can only unzip with DecompressionStream, which Safari before
    16.4 and Firefox before 113 do not have: there the scripts arrived as
    gibberish and the page stayed blank under a red error. The server gzips the
    whole file on its way out in any case, so little is lost on the wire."""
    import base64
    import gzip

    def change(assets):
        for a in assets.values():
            if a.get('compressed'):
                a['data'] = base64.b64encode(gzip.decompress(base64.b64decode(a['data']))).decode('ascii')
                a['compressed'] = False

    return edit_manifest(html, change)


# --- 11. the clips' pictures --------------------------------------------------
# The climb shows each story's clip as a WebP made from its SVG drawing by
# tools/make-clip-webp.py, which notes the drawing it used. A clip redrawn
# since would leave the page showing the old picture with nothing to say so.
CLIP_DIR = ROOT / "art" / "clips"
CLIP_RECORD = CLIP_DIR / "webp-made-from.json"


def check_clip_pictures() -> None:
    import hashlib
    made = json.loads(CLIP_RECORD.read_text()) if CLIP_RECORD.exists() else {}
    stale = [s.name for s in sorted(CLIP_DIR.glob("story-*.svg"))
             if not s.with_suffix(".webp").exists()
             or made.get(s.name) != hashlib.sha1(s.read_bytes()).hexdigest()]
    if stale:
        nums = " ".join(str(n) for n in sorted({int(n[6:8]) for n in stale}))
        sys.exit("These clips were redrawn after their .webp was made, and the page shows the .webp:\n  "
                 + "\n  ".join(stale) + f"\nRun:  python3 tools/make-clip-webp.py {nums}")


def main() -> int:
    check_clip_pictures()
    html = INDEX.read_text(encoding="utf-8")
    m = TEMPLATE_RE.search(html)
    if not m:
        sys.exit("No __bundler/template block found in index.html.")

    doc = json.loads(m.group(2).strip())
    patched = patch_template(doc)
    if patched == doc:
        return 0
    patched = drop_unused(patched)

    enc = json.dumps(patched)
    # "</script>" inside the string would close the surrounding <script> tag
    enc = enc.replace("</", "<\\u002F")

    out = html[: m.start(2)] + "\n" + enc + "\n" + html[m.end(2):]
    out = fix_splash(out)
    out = forget_unused(out, patched)
    out = unpack_scripts(out)
    out = name_page(out)
    for host in ('fonts.googleapis.com', 'fonts.gstatic.com'):
        if host in out:
            sys.exit(f"The page still names {host}: a visit would contact Google again.")
    INDEX.write_text(out, encoding="utf-8")
    print("Wired stories-data.js into index.html.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
