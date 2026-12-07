/* ---------------------------------------------------------------------------
   MRI 25th Anniversary — the ascent
   ---------------------------------------------------------------------------
   The Mountain Journey as one climb through all 25 stories, drawn into the
   empty host the page renders ([data-mri-climb]).

     1. The landscape fills the screen, without its route or its numbers; a
        blinking sign in the open sky beside it asks the reader to scroll.
     2. As they do, the landscape shrinks a little and moves left, and the
        reader slides in from the right, overlapping it.
     3. The stories follow in climbing order, each one climbing over the last
        while that one shrinks back and dims (the hand-over of the Intact
        scrolly's areas). The route traces itself to each story's station as
        that story opens, and the station's number appears on the path.
     4. The 25 numbers at the top of the reader jump to any story, and the
        theme tabs above them filter the numbers. On a phone only one line
        sits at the top (back, the story count, next, "All stops"); it slides
        away with the page bar while the reader scrolls down, and any scroll
        up brings both back. The numbers open in a sheet from the bottom,
        with the themes folded into one tab above them.
     5. A story's text keeps its authors' numbered citations; its
        "Bibliography" link opens the reference list as a page of its own
        (a modal dialog), and only on that click.

   Like embeds.js, this file sits outside the page bundle: a
   Claude Design re-export never touches it, and deleting it leaves the page
   working, without the climb. It needs gsap, Flip and ScrollTrigger (all in
   vendor/), stories-data.js, art/route.json and art/stations.json (the stations' plate positions;
   the art/range-*-stations.json render by-products are git-ignored, so not served).

   Deep links: index.html#climb-7 opens the climb at station 7.
   Tunable values sit in CLIMB below.
--------------------------------------------------------------------------- */
(function () {
  'use strict';

  var CLIMB = {
    runway: 0.8,          // screens of scroll while the landscape gives way to the reader
    landScale: 0.84,      // how far the landscape shrinks
    overlap: 56,          // px the reader overlaps the landscape
    recedeScale: 0.06,    // how much a story shrinks as the next climbs over it
    recedeFade: 0.5,      // and how far it dims
    opensAt: 0.55,        // a story opens when its top passes this share of the screen
    markerRise: 46,       // marker height above its foot, in plate units
    traceSpeed: 6,        // seconds to trace the whole route (each leg is clamped to 0.5–2.4 s)
    hintX: 1780,          // the plate's x (of 2400) the "Scroll down to start" sign is centred on: above the "open-pit mine" label.
                          // Its height lines up with the chapter title (ascent.css, .climb-hint) — adjust both there and here
    retryAfter: 1500,     // ms before the one further try at a file that did not arrive
    failed: 'The stories could not be loaded. Please reload the page.',  // adjust the notice's words here
    // the notice's look when ascent.css itself did not arrive: keep in step with .climb-failed in ascent.css
    failedLook: "margin:0;padding:72px 24px;text-align:center;font:italic 400 17px/1.5 Jost,'Century Gothic',system-ui,sans-serif;color:var(--mri-text-dim)"
  };

  var me = document.currentScript;
  var tag = (me && /[?&]v=([^&#]+)/.exec(me.src)) || null;
  var V = tag ? '?v=' + tag[1] : '';
  var C = null;                                           // the stories (stories-data.js), set once everything below is known to be here

  var NS = 'http://www.w3.org/2000/svg';
  var still = matchMedia('(prefers-reduced-motion: reduce)');
  var pad = function (n) { return (n < 10 ? '0' : '') + n; };
  var theme = function () { return document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark'; };
  function el(tagName, cls, html) { var e = document.createElement(tagName); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function svg(tagName, attrs, parent) {
    var e = document.createElementNS(NS, tagName);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }

  /* A point every `step` units along the route, worked out in plain arithmetic. The route is one chain of
     quadratic curves (make-ascent-art.py writes only M and Q). Asking the browser for each point
     (getPointAtLength) starts again from the path's first curve on every call: some 1,600 calls froze the
     page for two to three seconds on a laptop, and for far longer on a phone. Returns null for any other
     kind of path, so the caller can fall back on the browser. */
  function alongRoute(d, step) {
    var cmd = d.match(/[a-zA-Z]/g), n = (d.match(/-?\d*\.?\d+/g) || []).map(Number);
    if (!cmd || /[^MQ]/.test(cmd.join(''))) return null;
    var SUB = 32;                                         // chords per curve; the stations land where the browser's own measure puts them
    var pts = [], k = 0, x0 = 0, y0 = 0, cum = 0, next = 0;
    for (var c = 0; c < cmd.length; c++) {
      if (cmd[c] === 'M') { x0 = n[k++]; y0 = n[k++]; continue; }
      var x1 = n[k++], y1 = n[k++], x2 = n[k++], y2 = n[k++], px = x0, py = y0;
      for (var j = 1; j <= SUB; j++) {
        var t = j / SUB, u = 1 - t, qx = u * u * x0 + 2 * u * t * x1 + t * t * x2, qy = u * u * y0 + 2 * u * t * y1 + t * t * y2;
        var len = Math.sqrt((qx - px) * (qx - px) + (qy - py) * (qy - py));
        while (next <= cum + len) { var f = len ? (next - cum) / len : 0; pts.push([px + (qx - px) * f, py + (qy - py) * f]); next += step; }
        cum += len; px = qx; py = qy;
      }
      x0 = x2; y0 = y2;
    }
    return k === n.length ? pts : null;
  }

  /* ----- a story's blocks (stories-data.js) ----- */
  function attr(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;'); }
  function pic(d, eager) {                                   // width/height hold the layout before the photo arrives
    return '<img alt="' + attr(d.alt) + '" src="' + attr(d.src) + '"' + (d.w ? ' width="' + d.w + '" height="' + d.h + '"' : '') +
      ' loading="' + (eager ? 'eager' : 'lazy') + '" decoding="async">';
  }
  function cap(x) { return x ? '<figcaption>' + x + '</figcaption>' : ''; }
  function block(bk) {
    switch (bk.t) {
      case 'sub': return '<h4>' + bk.x + '</h4>';
      case 'quote': return '<blockquote>' + bk.x + '</blockquote>';
      case 'note': return '<p class="climb-note">' + bk.x + '</p>';
      case 'fig': return '<figure class="climb-fig' + (bk.h > bk.w ? ' is-tall' : '') + '">' + pic(bk) + cap(bk.caption) + '</figure>';
      case 'gallery': return '<figure class="climb-gallery"><div class="climb-gallery-grid">' +
        bk.items.map(function (it) { return '<figure>' + pic(it) + cap(it.caption) + '</figure>'; }).join('') + '</div>' + cap(bk.caption) + '</figure>';
      case 'zones': return '<figure class="climb-zones"><ol>' +              // one band per zone, the top of the mountain first
        bk.items.map(function (z) {
          return '<li><span class="climb-zone-text"><span class="climb-zone-name">' + z.name + '</span><span class="climb-zone-range">' + z.range + '</span></span>' +
            pic({ src: z.src, w: z.w, h: z.h, alt: '' }) + '</li>';
        }).join('') + '</ol>' + cap(bk.caption) + '</figure>';
      default: return '<p>' + bk.x + '</p>';
    }
  }

  /* ----- a story's bibliography: its own page, opened only from the story's "Bibliography" link ----- */
  var bib = null, bibFrom = null;
  function openBib(story, order, from) {
    if (!bib) {
      bib = el('dialog', 'climb-bibdlg');
      bib.setAttribute('aria-labelledby', 'climb-bib-title');
      bib.addEventListener('click', function (e) { if (e.target === bib) bib.close(); });   // a click on the backdrop
      bib.addEventListener('close', function () {
        document.documentElement.classList.remove('climb-lock');
        if (bibFrom) bibFrom.focus({ preventScroll: true });
      });
      document.body.appendChild(bib);
    }
    bibFrom = from;
    var refs = story.refs || [], more = story.further || [];
    bib.innerHTML = '<div class="climb-bibpage">' +
      '<button type="button" class="climb-bib-close" aria-label="Close the bibliography">×</button>' +
      '<h2 id="climb-bib-title">Bibliography</h2>' +
      '<p class="climb-bib-of">Story ' + order + ': ' + story.title + '</p>' +
      (refs.length ? '<ol>' + refs.map(function (r) { return '<li value="' + r.n + '">' + r.x + '</li>'; }).join('') + '</ol>' : '') +
      (more.length ? '<h3>Further reading</h3><ul>' + more.map(function (r) { return '<li>' + r.x + '</li>'; }).join('') + '</ul>' : '') + '</div>';
    bib.querySelector('.climb-bib-close').addEventListener('click', function () { bib.close(); });
    document.documentElement.classList.add('climb-lock');
    bib.showModal();
    bib.scrollTop = 0;
  }

  /* ----- a story's own link, copied from the line under its authors ----- */
  var LINK = { label: 'Copy link to share this story', done: 'Link copied', shown: 2200 };      // adjust the words here; shown: how long the answer stays, ms
  function copyLink(story, label) {
    var url = new URL('stories/' + story.slug + '/', location.href).href;                 // wherever the page lives, its stories/ folder is beside it
    function ask() { window.prompt('Copy this link:', url); }                             // no clipboard here (a plain http address, an embed): show it instead
    if (!navigator.clipboard) { ask(); return; }
    navigator.clipboard.writeText(url).then(function () {
      label.textContent = LINK.done;
      clearTimeout(label.back);
      label.back = setTimeout(function () { label.textContent = LINK.label; }, LINK.shown);
    }, ask);
  }

  /* the stylesheet first: the layout is measured, so it must have applied. Asked for once more if it
     does not arrive; without it the climb would be drawn unstyled, so it then gives way to the notice. */
  var styled = false;
  function sheetFrom(last) {
    return new Promise(function (ok, fail) {
      var l = document.createElement('link');
      l.rel = 'stylesheet'; l.href = 'ascent.css' + V;
      l.onload = function () { styled = true; ok(); };
      l.onerror = function () {
        l.remove();
        if (last) return fail(new Error('ascent.css did not arrive'));
        later().then(function () { return sheetFrom(true); }).then(ok, fail);
      };
      document.head.appendChild(l);
    });
  }
  var sheet = sheetFrom(false);
  sheet.catch(function () { });                         // reported below, with the rest
  function later() { return new Promise(function (ok) { setTimeout(ok, CLIMB.retryAfter); }); }
  function json(u, last) {                                // a data file, asked for once more if it does not arrive
    return fetch(u + V).then(function (r) { if (!r.ok) throw new Error(u + ': ' + r.status); return r.json(); })
      .catch(function (e) { if (last) throw e; return later().then(function () { return json(u, true); }); });
  }

  /* A host counts once the page has drawn it (see embeds.js): before that it
     sits inside the unrendered <x-dc> template. */
  function hostOf() {
    var all = document.querySelectorAll('[data-mri-climb]');
    for (var i = 0; i < all.length; i++) if (!all[i].closest('x-dc')) return all[i];
    return null;
  }

  var root = null, api = null;
  function place() {
    var host = hostOf();
    if (!host || !root || root.parentNode === host) return;
    host.appendChild(root);
    if (api) { api.watch(host.parentElement); api.relayout(); }
  }

  /* The climb stands on four scripts the page loads before this one, and on two data files. Whatever
     did not arrive is asked for once more. If it still fails, one line in the climb's place says so:
     until this, the section simply stayed empty. */
  var NEEDS = [['MRI_CONTENT', 'stories-data.js'], ['gsap', 'vendor/gsap.min.js'], ['Flip', 'vendor/Flip.min.js'], ['ScrollTrigger', 'vendor/ScrollTrigger.min.js']];
  function lacking() { return NEEDS.filter(function (n) { return !window[n[0]]; }); }
  function again(file) {                                  // the page's own tag for it carries the right address
    return new Promise(function (ok) {
      var first = document.querySelector('script[src*="' + file + '"]'), s = document.createElement('script');
      s.src = first ? first.getAttribute('src') : file + V;
      s.onload = s.onerror = ok;
      document.head.appendChild(s);
    });
  }
  function show() {
    function go() {
      place();
      new MutationObserver(place).observe(document.body, { childList: true, subtree: true });
    }
    if (document.body) go(); else document.addEventListener('DOMContentLoaded', go);
  }
  (lacking().length ? later() : Promise.resolve()).then(function () {
    return lacking().reduce(function (p, n) { return p.then(function () { return again(n[1]); }); }, Promise.resolve());
  }).then(function () {
    if (lacking().length) throw new Error('missing ' + lacking().map(function (n) { return n[1]; }).join(', '));
    C = window.MRI_CONTENT;
    gsap.registerPlugin(ScrollTrigger, Flip);
    return Promise.all([sheet, json('art/stations.json'), json('art/route.json')]);
  }).then(function (r) {
    root = build(r[1], r[2]);
    show();
  }).catch(function (e) {
    if (window.console) console.warn('[climb] not drawn:', e);
    root = el('p', 'climb-failed', CLIMB.failed);
    root.setAttribute('role', 'status');
    if (!styled) root.style.cssText = CLIMB.failedLook;
    show();
  });

  function build(st, route) {
    var byStory = {};
    C.STORIES.forEach(function (s) { byStory[s.num] = s; });
    var stations = st.stations.slice().sort(function (a, b) { return a.order - b.order; });
    var N = stations.length;

    /* ----- markup ----- */
    var climb = el('div', 'climb');
    var stage = el('div', 'climb-stage');
    var title = el('div', 'climb-title', '<h2>The mountain journey</h2><p>Twenty-five stories, from the valley floor to the summit ice.</p>');   // adjust the chapter's words here
    var land = el('div', 'climb-land');
    var plate = el('img'); plate.alt = 'The mountain range the 25 stories climb, from the valley town to the summit glacier';
    var ov = svg('svg', { viewBox: '0 0 ' + st.width + ' ' + st.height });
    var hint = el('div', 'climb-hint', '<span class="climb-pulse label">Scroll down to start</span><span class="climb-pulse arrow" aria-hidden="true">↓</span>');
    land.append(plate, ov);
    // the landscape picture, asked for once more if it does not arrive; if it still fails, the land stays
    // empty rather than showing the route and markers over nothing (ascent.css, .climb-land.is-missing)
    plate.addEventListener('load', function () { land.classList.remove('is-missing'); });
    plate.addEventListener('error', function () {
      var src = plate.getAttribute('src');
      if (!src) return;
      if (plate.retried !== src) {
        plate.retried = src;
        later().then(function () { if (plate.getAttribute('src') === src) { plate.removeAttribute('src'); plate.src = src; } });
      } else land.classList.add('is-missing');
    });
    stage.append(title, land, hint);                       // the sign sits on the stage, level with the title, over the plate's right side
    var reader = el('div', 'climb-reader');
    var head = el('div', 'climb-head');
    var numsEl = el('div', 'climb-nums'); numsEl.setAttribute('aria-label', 'Jump to a story');
    var tabsEl = el('div', 'climb-tabs'); tabsEl.setAttribute('aria-label', 'Show only the stories on one theme');
    // phones pin only this line; the numbers and theme tabs open in a sheet from "All stops"
    var brief = el('div', 'climb-brief',
      '<button type="button" class="climb-step" data-d="-1">‹</button>' +
      '<p class="climb-count"></p>' +
      '<button type="button" class="climb-step" data-d="1">›</button>' +
      '<span class="climb-on"></span>' +
      '<button type="button" class="climb-all" aria-haspopup="dialog">All stops</button>');   // adjust the button's words here
    head.append(brief, tabsEl, numsEl);                     // the themes above the numbers they filter
    var cardsEl = el('div');
    reader.append(head, cardsEl);
    climb.append(stage, reader);

    /* ----- the route over the bare landscape ----- */
    var casing = svg('path', { d: route.d, class: 'climb-casing' }, ov);
    var line = svg('path', { d: route.d, class: 'climb-line' }, ov);
    var total = line.getTotalLength();
    [casing, line].forEach(function (p) { p.style.strokeDasharray = total + ' ' + total; p.style.strokeDashoffset = total; });
    // where each station falls along it: sample once, walk forward, and take
    // the first pass of the route that reaches the station's foot
    var STEP = 3, pts = alongRoute(route.d, STEP);
    if (!pts) {                                           // not the route's usual shape: the browser measures it
      pts = [];
      for (var l = 0; l <= total; l += STEP) { var q = line.getPointAtLength(l); pts.push([q.x, q.y]); }
    }
    var from = 0;
    var Ls = stations.map(function (s) {
      var best = Infinity, bi = from;
      for (var i = from; i < pts.length; i++) {
        var d = Math.pow(pts[i][0] - s.anchor_x, 2) + Math.pow(pts[i][1] - s.anchor_y, 2);
        if (d < best) { best = d; bi = i; }
        if (best < 36 && d > best + 400) break;
      }
      from = bi;
      return bi * STEP;
    });
    var marks = stations.map(function (s, k) {
      var g = svg('g', { class: 'climb-st' }, ov);
      var cy = s.anchor_y - CLIMB.markerRise;
      svg('line', { class: 'leader', x1: s.anchor_x, y1: s.anchor_y, x2: s.anchor_x, y2: cy + 24 }, g);
      svg('circle', { class: 'foot', cx: s.anchor_x, cy: s.anchor_y, r: 3.5 }, g);
      var badge = svg('g', { class: 'badge' }, g);                                  // circle + number: grows when current (ascent.css)
      svg('circle', { class: 'ring', cx: s.anchor_x, cy: cy, r: 24 }, badge);       // adjust marker size here
      svg('text', { x: s.anchor_x, y: cy + 8 }, badge).textContent = s.order;
      gsap.set(g, { svgOrigin: s.anchor_x + ' ' + s.anchor_y, scale: 0.6 });
      g.addEventListener('click', function () { jump(k); });
      return g;
    });
    hint.style.setProperty('--fx', String(CLIMB.hintX / st.width));

    /* ----- the reader: numbers, theme tabs, the stories ----- */
    // a story without its final text shows only its number, its clip and the notice: its working
    // title, authors and themes stay in stories-data.js until the text is in
    function ready(story) { return story.status === 'draft'; }
    function name(story) { return ready(story) ? story.title : 'in development'; }
    var nums = [], wraps = [], cards = [], clips = [], first = null;
    stations.forEach(function (s, k) {
      var story = byStory[s.story];
      var b = el('button', 'climb-num'); b.type = 'button'; b.textContent = s.order;
      b.title = name(story); b.setAttribute('aria-label', 'Story ' + s.order + ': ' + name(story));
      b.addEventListener('click', function () { jump(k); });
      numsEl.appendChild(b); nums.push(b);

      var pills = (story.tags || []).map(function (t) {
        return '<span class="climb-pill" style="--c:' + (C.TAG_COLORS[t] || 'var(--mri-text-dim)') + '">' + t + '</span>';
      }).join('');
      var by = (story.authors || []).map(function (a) { return a.name + (a.institution ? ', ' + a.institution : ''); }).join('; ');
      var html = (ready(story)
        ? '<p class="climb-kick">Story ' + s.order + ' of ' + N + pills + '</p>' +
          '<h3>' + story.title + '</h3>' + (by ? '<p class="climb-by">' + by + '</p>' : '') +
        (story.slug ? '<button type="button" class="climb-link"><span aria-live="polite">' + LINK.label + '</span></button>' : '')
        : '<p class="climb-kick" role="heading" aria-level="3">Story ' + s.order + ' of ' + N + '</p>') +
        '<div class="climb-clip"><img alt="" loading="' + (k < 2 ? 'eager' : 'lazy') + '" data-story="' + pad(s.story) + '"></div>';
      if (ready(story)) {
        if (story.lead) html += '<p class="climb-lead">' + story.lead + '</p>';
        if (story.image) html += '<figure>' + pic(story.image, k < 2) +
          (story.image.caption ? '<figcaption>' + story.image.caption + '</figcaption>' : '') + '</figure>';
        html += '<div class="climb-body">' + (story.body || []).map(block).join('') +
          ((story.refs || []).length + (story.further || []).length
            ? '<p class="climb-bib"><button type="button" class="climb-bib-open" aria-haspopup="dialog">Bibliography</button>' +   // adjust the link's words here
              '<span>' + ((story.refs || []).length ? story.refs.length + ' references' : 'Further reading') + '</span></p>'
            : '') + '</div>';
      } else {
        html += '<p class="climb-pending">' + C.PENDING_TEXT + '</p>';
      }
      var w = el('div', 'climb-wrap'), c = el('article', 'climb-card', html);
      c.id = 'climb-story-' + s.order;
      var bb = c.querySelector('.climb-bib-open');
      if (bb) bb.addEventListener('click', function () { openBib(story, s.order, bb); });
      var lb = c.querySelector('.climb-link');
      if (lb) lb.addEventListener('click', function () { copyLink(story, lb.firstChild); });
      if (k) w.appendChild(c);
      else { first = el('div', 'climb-hold'); first.appendChild(c); w.appendChild(first); }   // story 1 has a holder of its own: see layout()
      cardsEl.appendChild(w);
      wraps.push(w); cards.push(c); clips.push(c.querySelector('.climb-clip img'));
    });
    // after the last number, on its line: back to the journey's opening screen, as the page bar's "The Journey" does.
    // The last stop and the button wrap as one, so they always share a line.
    var backBtn = el('button', 'climb-back', 'Back to the start'); backBtn.type = 'button';   // adjust the button's words here
    backBtn.addEventListener('click', function () {
      var a = document.querySelector('header a[href="#journey"]'), j = document.getElementById('journey');
      if (a) a.click(); else if (j) j.scrollIntoView();
    });
    var endEl = el('span', 'climb-nums-end');
    endEl.append(nums[N - 1], backBtn);
    numsEl.appendChild(endEl);
    var moving = nums.concat([backBtn]);                    // what slides when a theme filters the numbers

    // the theme tabs filter the numbers, the way GSAP's flexbox-filtering demo does
    var flip = null;
    [null].concat(C.TAG_VOCABULARY).forEach(function (t) {
      var b = el('button', 'climb-tab'); b.type = 'button'; b.textContent = t || 'All stories';
      b.setAttribute('aria-pressed', t ? 'false' : 'true');
      if (t && C.TAG_COLORS[t]) b.style.setProperty('--c', C.TAG_COLORS[t]);
      b.addEventListener('click', function () {
        tabsEl.querySelectorAll('.climb-tab').forEach(function (x) { x.setAttribute('aria-pressed', 'false'); });
        b.setAttribute('aria-pressed', 'true');
        if (flip) flip.progress(1);
        var state = Flip.getState(moving);
        foldThemes(false);                                    // in the sheet the themes fold away as the numbers move
        stations.forEach(function (s, k) { nums[k].classList.toggle('is-out', !!t && (byStory[s.story].tags || []).indexOf(t) < 0); });
        if (!still.matches) flip = Flip.from(state, {
          duration: 0.5, ease: 'power1.inOut', scale: true, absolute: true,                    // adjust the slide here
          onEnter: function (els) { return gsap.fromTo(els, { opacity: 0, scale: 0.5 }, { opacity: 1, scale: 1, duration: 0.4, ease: 'power2.out', delay: 0.08 }); },
          onLeave: function (els) { return gsap.to(els, { opacity: 0, scale: 0.5, duration: 0.3, ease: 'power2.out' }); }
        });
        paintBrief();
      });
      tabsEl.appendChild(b);
    });

    /* ----- phones: one pinned line, and every stop in a sheet ----- */
    var steps = brief.querySelectorAll('.climb-step'), countEl = brief.querySelector('.climb-count');
    var onEl = brief.querySelector('.climb-on'), allBtn = brief.querySelector('.climb-all'), stopsDlg = null;
    function listed(i) { return i >= 0 && i < N && !nums[i].classList.contains('is-out'); }
    function neighbour(from, d) { var i = from + d; while (i >= 0 && i < N && !listed(i)) i += d; return listed(i) ? i : -1; }
    function paintBrief() {
      var at = Math.max(active, 0), on = tabsEl.querySelector('.climb-tab[aria-pressed="true"]');
      var only = on && on !== tabsEl.firstElementChild ? on : null;              // a theme filter is on
      countEl.innerHTML = '<span class="climb-sr">Story </span>' + (at + 1) +
        '<span class="climb-of"><span aria-hidden="true"> / </span><span class="climb-sr"> of </span>' + N + '</span>';
      onEl.textContent = only ? only.textContent : '';
      onEl.style.setProperty('--c', only ? only.style.getPropertyValue('--c') : '');
      if (themeVal) {                                         // the folded themes tab names the theme that is on
        themeVal.textContent = only ? only.textContent : 'All stories';
        themeVal.style.setProperty('--c', only ? only.style.getPropertyValue('--c') : '');
      }
      [neighbour(at, -1), neighbour(Math.max(active, -1), 1)].forEach(function (i, s) {
        steps[s].disabled = i < 0;
        steps[s].setAttribute('aria-label', (s ? 'Next story' : 'Previous story') +
          (i < 0 ? '' : ': ' + stations[i].order + ', ' + name(byStory[stations[i].story])));
      });
    }
    steps.forEach(function (b) {
      b.addEventListener('click', function () {
        var d = +b.getAttribute('data-d'), i = neighbour(d < 0 ? Math.max(active, 0) : Math.max(active, -1), d);
        if (i >= 0) jump(i);
      });
    });
    function stopsHome() {                                    // the tabs and numbers go back into the header
      if (numsEl.parentNode !== head) head.append(tabsEl, numsEl);
    }
    // in the sheet the theme tabs fold into one tab above the numbers, and open on a tap
    var themeBtn = null, themeList = null, themeVal = null;
    function foldThemes(open) {
      if (!themeBtn) return;
      themeBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
      themeList.hidden = !open;
    }
    // No overflow lock on the page while the sheet is open (unlike the bibliography): with one, the tabs'
    // Flip animation inside the sheet threw the page back to the top. A drag on the backdrop is stopped
    // instead, and the sheet's own overscroll-behavior keeps its scrolling to itself.
    allBtn.addEventListener('click', function () {
      if (!stopsDlg) {
        stopsDlg = el('dialog', 'climb-stops', '<div class="climb-stops-page"><div class="climb-stops-head">' +
          '<h2 id="climb-stops-title">All stops</h2>' +
          '<button type="button" class="climb-stops-close" aria-label="Close">×</button></div>' +
          '<button type="button" class="climb-theme" aria-expanded="false" aria-controls="climb-themes">' +
            '<span class="climb-theme-k">Theme</span><span class="climb-theme-v"></span>' +
            '<span class="climb-theme-chev" aria-hidden="true">›</span></button>' +   // adjust the tab's words here
          '<div class="climb-themes" id="climb-themes" hidden></div></div>');
        stopsDlg.setAttribute('aria-labelledby', 'climb-stops-title');
        themeBtn = stopsDlg.querySelector('.climb-theme'); themeList = stopsDlg.querySelector('.climb-themes');
        themeVal = themeBtn.querySelector('.climb-theme-v');
        themeBtn.addEventListener('click', function () {      // the numbers make room as the themes open, and close up again
          var open = themeList.hidden;
          if (flip) flip.progress(1);
          var state = Flip.getState(moving);
          foldThemes(open);
          if (still.matches) return;
          flip = Flip.from(state, { duration: 0.28, ease: 'power2.out' });                    // adjust the opening here
          if (open) gsap.fromTo(themeList, { opacity: 0, y: -6 }, { opacity: 1, y: 0, duration: 0.22, ease: 'power2.out', clearProps: 'opacity,transform' });
        });
        paintBrief();
        stopsDlg.querySelector('.climb-stops-close').addEventListener('click', function () { stopsDlg.close(); });
        stopsDlg.addEventListener('click', function (e) {
          if (e.target === stopsDlg) stopsDlg.close();                                  // a tap on the backdrop
          else if (e.target.closest('.climb-num, .climb-back')) { stopsHome(); stopsDlg.close(); }    // a stop or the way back: close first, then its own jump runs
        }, true);
        stopsDlg.addEventListener('touchmove', function (e) { if (e.target === stopsDlg) e.preventDefault(); }, { passive: false });
        stopsDlg.addEventListener('close', function () { stopsHome(); foldThemes(false); allBtn.focus({ preventScroll: true }); });
        climb.appendChild(stopsDlg);                         // inside the climb, so it takes the route's colours
      }
      themeList.append(tabsEl); stopsDlg.firstChild.append(numsEl);
      stopsDlg.showModal();
      var cur = nums[Math.max(active, 0)];
      if (cur) cur.focus({ preventScroll: true });
    });
    matchMedia('(min-width: 960px)').addEventListener('change', function (m) {   // widened past the phone layout: the sheet goes
      if (m.matches && stopsDlg && stopsDlg.open) stopsDlg.close();
    });

    /* ----- the theme: the plate, the route's colours and the clips follow it ----- */
    /* The stories the reader has passed lie stacked under the one on screen: hidden, but "in view" as
       far as the browser's lazy loading can tell. Swapping every clip on a change of theme therefore
       fetched all the clips already seen at once (19 MB after a full read, as SVG). A covered story keeps the
       clip it has and takes the new one as it comes back; the one lying just under the story on screen
       takes it straight away, so it is there before it shows. */
    // each clip is a WebP made from the SVG drawing of the same name: tools/make-clip-webp.py
    function clipSrc(i) { return 'art/clips/story-' + clips[i].getAttribute('data-story') + '-' + theme() + '.webp' + V; }
    function covered(i) { return cards[i].style.visibility === 'hidden'; }
    function freshClip(i) { if (i >= 0 && i < N && clips[i].getAttribute('src') !== clipSrc(i)) clips[i].src = clipSrc(i); }
    function paint() {
      var t = theme(), c = route[t];
      plate.src = 'art/range-' + t + '-bare.svg' + V;
      climb.style.setProperty('--climb-sky0', c.sky[0]); climb.style.setProperty('--climb-sky1', c.sky[1]);
      ['casing', 'line', 'leader', 'fill', 'ring', 'text'].forEach(function (k) { climb.style.setProperty('--climb-' + k, c[k]); });
      clips.forEach(function (im, i) { if (!covered(i) || i === N - 1 || !covered(i + 1)) freshClip(i); });
    }
    paint();
    new MutationObserver(paint).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

    /* ----- geometry: each story holds still while the next climbs over it ----- */
    var desk = matchMedia('(min-width: 960px)');
    var runway = function () { return desk.matches ? innerHeight * CLIMB.runway : 0; };
    // The screen's height without the browser's own toolbars (100svh). On a phone the address bar comes
    // and goes each time the reader changes direction, and measuring the stories against it made them jump.
    var probe = el('div', 'climb-probe'); climb.appendChild(probe);
    function screenH() { return probe.offsetHeight || innerHeight; }
    // bar: the page bar; hh: the reader header; LAND: where a story's top lands after a jump, just below
    // both; TOP: where it holds. On a phone the bar and the header slide away while the reader scrolls
    // down, so a story holds at the very top and the two cover its first lines only on the way back up.
    var hh = 0, bar = 0, LAND = 0, TOP = 0, vh = 0, sig = '';
    function absTop(e) { return e.getBoundingClientRect().top + scrollY; }
    function barH() { var b = document.querySelector('header[data-screen-label="Top bar"]'); return b ? b.offsetHeight : 0; }
    // The numbers hold the room that all 25 and the button take, so a theme filter never moves the stories
    // (at some widths the button needs a third line). The phone's sheet keeps its own room (ascent.css).
    function holdNums() {
      if (flip && flip.isActive()) return;                 // mid-slide the numbers are lifted out of the flow: keep the last measure
      numsEl.style.minHeight = '';
      if (numsEl.parentNode !== head || !numsEl.offsetParent) return;
      var out = nums.filter(function (b) { return b.classList.contains('is-out'); });
      out.forEach(function (b) { b.classList.remove('is-out'); });
      var h = numsEl.offsetHeight;
      out.forEach(function (b) { b.classList.add('is-out'); });
      numsEl.style.minHeight = h + 'px';
    }
    function layout() {                                   // true when anything moved
      holdNums();
      bar = barH(); hh = head.offsetHeight; vh = screenH();
      LAND = bar + hh; TOP = desk.matches || still.matches ? LAND : 0;   // with reduced motion the bar never slides away
      climb.style.setProperty('--bar', bar + 'px');
      climb.style.setProperty('--hh', hh + 'px');
      climb.style.setProperty('--hold', TOP + 'px');
      var Vv = vh - TOP, r = runway(), hs = [];
      cards.forEach(function (c, i) {
        var h = c.offsetHeight, last = i === N - 1;
        c.style.top = Math.min(TOP, vh - h) + 'px';         // a long story scrolls, then holds at its foot
        wraps[i].style.height = (h + (last ? 0 : Vv) + (i === 0 ? r : 0)) + 'px';
        wraps[i].style.marginBottom = last ? '0px' : (-Vv) + 'px';
        // the opening scrolls past story 1: its holder keeps it below the header until the reader is in
        // place, and only then does a story taller than the screen start to scroll
        if (i === 0) first.style.height = (h + (last ? 0 : Vv)) + 'px';
        hs.push(h);
      });
      var now = [innerWidth, vh, bar, hh, r, Math.round(absTop(climb))].concat(hs).join();
      var moved = now !== sig; sig = now;
      return moved;
    }
    var queued = false;
    function relayout() {                                 // after a resize, a font or a photo: refresh only if something moved
      if (queued) return; queued = true;
      requestAnimationFrame(function () { queued = false; if (!climb.isConnected) return; if (layout()) { ScrollTrigger.refresh(); hold(); } });
    }
    cards.forEach(function (c) { c.querySelectorAll('figure img').forEach(function (im) { im.addEventListener('load', relayout); }); });
    addEventListener('resize', relayout);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(relayout);
    // A story also changes height when a webfont takes over from its stand-in, and that can come after
    // the fonts were reported ready: the stories then stayed laid out for the taller text, the page was
    // some 3,000 px too long on a phone, and a far jump landed in the middle of a story. So any change
    // in a story's height is measured again (relayout waits for the next frame and refreshes only if
    // something moved).
    // The page around the climb is watched too (from place()): when something above it settles late, the
    // climb moves without any story changing, and on a phone a jump to story 1 landed there without
    // opening it.
    var sized = window.ResizeObserver ? new ResizeObserver(relayout) : null;
    if (sized) cards.forEach(function (c) { sized.observe(c); });

    /* ----- the opening: the landscape gives way to the reader ----- */
    gsap.matchMedia().add('(min-width: 960px)', function () {
      gsap.set(reader, { xPercent: 104 });
      var tl = gsap.timeline({ defaults: { ease: 'none' } })
        .to(hint, { autoAlpha: 0, duration: 0.15 }, 0)            // the chapter title stays with the landscape
        .to(land, {
          scale: CLIMB.landScale, ease: 'power2.inOut', duration: 1,
          x: function () { return (innerWidth - reader.offsetWidth + CLIMB.overlap) / 2 - innerWidth / 2; }
        }, 0)
        .to(reader, { xPercent: 0, ease: 'power2.out', duration: 0.8 }, 0.2);
      ScrollTrigger.create({
        trigger: climb, start: function () { return 'top ' + bar + 'px'; }, end: function () { return '+=' + runway(); },
        scrub: 0.6, animation: tl, invalidateOnRefresh: true
      });
      relayout();
    });

    // each story recedes as the next one climbs over it
    wraps.forEach(function (w, i) {
      if (!i) return;
      var prev = cards[i - 1], promoted = false;
      ScrollTrigger.create({
        start: function () { return absTop(w) - vh; },
        end: function () { return absTop(w) - TOP; },
        scrub: true,
        onUpdate: function (self) {
          var p = self.progress, on = p > 0 && p < 1;
          if (on !== promoted) { promoted = on; prev.style.willChange = on ? 'transform, opacity' : ''; }
          prev.style.transform = p ? 'scale(' + (1 - CLIMB.recedeScale * p) + ')' : '';
          prev.style.opacity = String(1 - CLIMB.recedeFade * p);
          prev.style.visibility = p >= 1 ? 'hidden' : '';            // fully covered: stop painting it
          if (p < 1) { freshClip(i - 1); freshClip(i - 2); }         // back in view, and the next to come back: their clips in the theme of the moment
        }
      });
    });

    // on a phone the header slides away with the page bar, but only once it is pinned (ascent.css)
    ScrollTrigger.create({
      trigger: reader, start: function () { return 'top ' + bar + 'px'; }, end: 'bottom top',
      toggleClass: { targets: climb, className: 'is-stuck' }
    });
    function barBack() { if (window.MRI_BAR && MRI_BAR.show) MRI_BAR.show(); }   // the bar and the header back on screen
    head.addEventListener('focusin', barBack);

    /* ----- which story is open: the route traces to it ----- */
    var linked = -1, linkStop = -1, linkHash = '';          // a link that opened the page at a story: see fromHash()
    var active = -2, path = { p: 0 }, shown = new Array(N).fill(false), traceTw = null, starts = [];
    paintBrief();
    function measure() {
      starts = stations.map(function (_, i) {
        return i === 0 ? absTop(climb) - bar + runway() * 0.85 : absTop(wraps[i]) - vh * CLIMB.opensAt;
      });
    }
    ScrollTrigger.addEventListener('refresh', function () { measure(); update(); });   // and which story is open, by the new measures: nothing else says so until the next scroll
    function draw() {
      var off = total - path.p;
      casing.style.strokeDashoffset = off; line.style.strokeDashoffset = off;
      for (var k = 0; k < N; k++) {
        var vis = k <= active && Ls[k] <= path.p + 1;
        if (vis !== shown[k]) {
          shown[k] = vis;
          gsap.to(marks[k], vis ? { opacity: 1, scale: 1, duration: 0.35, ease: 'power3.out' }
                                : { opacity: 0, scale: 0.6, duration: 0.2, ease: 'power2.out' });
        }
      }
    }
    function setActive(i) {
      if (i === active) return;
      active = i;
      if (linkHash && linked < 0 && i !== linkStop) dropHash();
      nums.forEach(function (b, k) {
        b.classList.toggle('is-current', k === i); b.classList.toggle('is-passed', k < i);
        if (k === i) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current');
      });
      marks.forEach(function (g, k) { g.classList.toggle('is-current', k === i); });
      if (i >= 0) ov.appendChild(marks[i]);          // the larger current marker is drawn over its neighbours
      paintBrief();
      var target = i < 0 ? 0 : Ls[i], span = Math.abs(target - path.p) / total;
      traceTw = gsap.to(path, {
        p: target, overwrite: true, onUpdate: draw, onComplete: draw, ease: 'power2.inOut',
        duration: still.matches ? 0 : Math.min(2.4, Math.max(0.5, span * CLIMB.traceSpeed))
      });
    }
    function update() {
      var y = scrollY, i = -1;
      for (var k = 0; k < N; k++) if (starts[k] <= y) i = k;
      setActive(i);
    }
    ScrollTrigger.create({ trigger: climb, start: 'top bottom', end: 'bottom top', onUpdate: update, onRefresh: update });

    // a number (or a station) jumps straight to its story; the route catches up
    function jump(k) {                                    // the header stays: a jump is not the reader scrolling down
      var y = k === 0 ? absTop(climb) - bar + runway() : absTop(wraps[k]) - LAND;
      window.scrollTo({ top: Math.ceil(y) + 1, behavior: 'instant' });
      barBack();
    }

    /* ----- a story's own link: stories/its-name/ sends the reader here as #its-name ----- */
    // linked: the stop a link has just opened, until the reader does something. The page is still settling
    // then: a webfont that arrived after the jump shortened every story above, and on a slow phone the
    // link opened 280 px into the text. So each time the layout moves, the story is put back in place.
    function fromHash() {
      var h = location.hash.slice(1), m = /^climb-(\d+)$/.exec(h), k = m ? +m[1] - 1 : -1;      // #climb-23, the stop's number, works too
      if (h && !m) stations.forEach(function (s, i) { if (byStory[s.story].slug === h) k = i; });
      if (k < 0 || k >= N) return;
      linked = linkStop = k; linkHash = location.hash;
      ScrollTrigger.clearScrollMemory('manual');            // on a reload the browser would put its own remembered place over this one
      jump(k);
    }
    function hold() { if (linked >= 0) jump(linked); }
    function letGo() { if (linked < 0) return; linked = -1; ScrollTrigger.clearScrollMemory('auto'); }
    ['wheel', 'touchstart', 'pointerdown', 'keydown'].forEach(function (e) {
      addEventListener(e, letGo, { passive: true, capture: true });
    });
    // once the reader is on another story the address stops naming the first one: a reload would throw them
    // back to it, and phones reload a tab by themselves
    function dropHash() {
      if (location.hash === linkHash) try { history.replaceState(history.state, '', location.pathname + location.search); } catch (e) { /* the address stays as it was */ }
      linkHash = '';
    }
    addEventListener('hashchange', fromHash);

    api = {
      watch: function (page) { if (sized && page) sized.observe(page); },
      relayout: function () { layout(); ScrollTrigger.refresh(); measure(); update(); hold(); fromHashOnce(); },
      jump: jump, finish: function () { if (traceTw) traceTw.progress(1); gsap.getTweensOf(marks).forEach(function (t) { t.progress(1); }); },
      state: function () { return { active: active, p: path.p }; }
    };
    var hashDone = false;
    function fromHashOnce() { if (hashDone) return; hashDone = true; requestAnimationFrame(fromHash); }
    window.MRI_CLIMB = api;
    return climb;
  }
})();
