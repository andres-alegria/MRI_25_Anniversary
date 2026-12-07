/* ---------------------------------------------------------------------------
   MRI 25th Anniversary — the live figures
   ---------------------------------------------------------------------------
   Draws the interactive figures into the empty hosts the page renders:

     [data-mri-globe]          the turning mountain globe beside the introduction
     [data-mri-timeline]       the policy timeline among the summary figures
     [data-mri-observatories]  the monitoring-stations dot map, same place
     [data-mri-hazards]        the populations & hazards risk map, same place
     [data-mri-glaciers]       the glacier mass-change chart, same place

   Each figure is a self-contained folder in figures/ (code, styles, words,
   data), the same files as its working copy outside the repo. Nothing there
   knows about this page; this file is the only link.

   The figures load after the page has drawn, so they never hold it up. The
   page asks for this file as embeds.js?v=<hash of it and the folders>, and
   that tag is passed on to every file loaded here, so a change to any of
   them reaches readers rather than a stale cached copy.

   The page re-renders on its own schedule — switching summary figures
   removes the timeline's host and later draws a fresh one — so each figure
   is built once and moved into whichever host is on the page. This file
   sits outside the bundle: delete it and the page still works, without the
   live figures.
--------------------------------------------------------------------------- */
(function () {
  'use strict';

  var me = document.currentScript;
  var tag = (me && /[?&]v=([^&#]+)/.exec(me.src)) || null;
  var V = tag ? '?v=' + tag[1] : '';

  var FIGURES = [
    {
      host: '[data-mri-globe]',
      not: window.matchMedia('(max-width: 760px)'),       // not on a phone, where the page hides it: its files are not fetched either
      dir: 'figures/globe/',
      css: ['globe.css'],
      js: ['globe-content.js', 'globe-data.js', 'globe.js'],
      draw: function (el) {
        window.MRIGlobe.mount(el, { texture: 'figures/globe/globe-mountains.png' + V });
      }
    },
    {
      host: '[data-mri-timeline]',
      dir: 'figures/timeline/',
      css: ['timeline.css'],
      js: ['timeline-content.js', 'timeline-data.js', 'timeline.js'],
      draw: function (el) { window.MRITimeline.mount(el); }
    },
    {
      host: '[data-mri-observatories]',
      dir: 'figures/observatories/',
      css: ['observatories.css'],
      js: ['observatories-content.js', 'observatories-data.js', 'observatories.js'],
      draw: function (el) { window.MRIObservatories.mount(el); }
    },
    {
      host: '[data-mri-hazards]',
      dir: 'figures/hazards/',
      css: ['hazards.css'],
      js: ['hazards-content.js', 'hazards-data.js', 'hazards-geo.js', 'hazards.js'],
      draw: function (el) { window.MRIHazards.mount(el); }
    },
    {
      host: '[data-mri-glaciers]',
      dir: 'figures/glaciers/',
      css: ['glaciers.css'],
      js: ['glaciers-content.js', 'glaciers-data.js', 'glaciers-map.js', 'glaciers.js'],
      draw: function (el) { window.MRIGlaciers.mount(el); }
    }
  ];

  var RETRY_AFTER = 1500;                                 // ms before the one further try at a file that did not arrive
  var FAILED = 'The figure could not be loaded. Please reload the page.';   // adjust the notice's words here
  var FAILED_LOOK = 'margin:0;padding:32px 0;font:italic 400 15px/1.5 Jost,system-ui,sans-serif;color:var(--mri-text-dim)';   // adjust the notice's look here
  var CARDS_FAILED = 'The data visualisations could not be loaded. Please reload the page.';   // adjust the section's notice here

  function load(f) {
    if (!f.loading) f.loading = fetchAll(f);
    return f.loading;
  }

  function script(src, last) {                            // one script, asked for once more if it does not arrive
    return new Promise(function (ok, fail) {
      var s = document.createElement('script');
      s.src = src;
      s.onload = ok;
      s.onerror = function () {
        s.remove();
        if (last) return fail();
        setTimeout(function () { script(src, true).then(ok, fail); }, RETRY_AFTER);
      };
      document.head.appendChild(s);
    });
  }

  function fetchAll(f) {
    /* The figures read their colours from CSS tokens when they mount, so a
       figure must not mount before its stylesheet has applied: on a first,
       uncached visit the scripts could land first, every token read empty,
       and the globe and the 1 Gt cube painted black until a reload. A
       stylesheet that fails still lets the figure draw. */
    var sheets = f.css.map(function (name) {
      return new Promise(function (ok) {
        var l = document.createElement('link');
        l.rel = 'stylesheet';
        l.href = f.dir + name + V;
        l.onload = ok;
        l.onerror = ok;
        document.head.appendChild(l);
      });
    });
    /* Fetched side by side (the preload hints), run one after another in the
       order listed: words and data first. Each waits for the one before it,
       so a file that arrives only on its second try still runs in its place.
       (The data files cannot simply be run twice: they declare constants.) */
    f.js.forEach(function (name) {
      var l = document.createElement('link');
      l.rel = 'preload';
      l.as = 'script';
      l.href = f.dir + name + V;
      document.head.appendChild(l);
    });
    var scripts = f.js.reduce(function (before, name) {
      return before.then(function () { return script(f.dir + name + V); });
    }, Promise.resolve());
    return Promise.all(sheets.concat([scripts]));
  }

  function sorry(host) {                                  // in the figure's place when it could not be fetched
    if (host.querySelector('[data-mri-embed-failed]')) return;
    var p = document.createElement('p');
    p.setAttribute('data-mri-embed-failed', '');
    p.setAttribute('role', 'status');
    p.style.cssText = FAILED_LOOK;
    p.textContent = FAILED;
    host.appendChild(p);
  }

  /* A host counts once the page has drawn it. Until then it sits inside the
     unrendered <x-dc> template, and anything put there would be copied into
     the page as a dead duplicate when the template renders. */
  function hostOf(f) {
    var all = document.querySelectorAll(f.host);
    for (var i = 0; i < all.length; i++) if (!all[i].closest('x-dc')) return all[i];
    return null;
  }

  function place() {
    if (cardsFailed) cardsSorry();
    /* if a slot was reused for a different figure (its data attribute
       changed under us), pull the old figure out before placing anything */
    FIGURES.forEach(function (f) {
      var h = f.el && f.el.parentNode;
      if (h && h.matches && !h.matches(f.host)) h.removeChild(f.el);
    });
    FIGURES.forEach(function (f) {
      var host = hostOf(f);
      if (!host || (f.not && f.not.matches && !f.el)) return;
      if (f.el) {
        if (f.el.parentNode !== host) host.appendChild(f.el);
        return;
      }
      if (f.failed) { sorry(host); return; }
      load(f).then(function () {
        if (f.el) return;
        var now = hostOf(f);
        if (!now) return;                      /* the host left while loading; the next render brings it back */
        f.el = document.createElement('div');
        now.appendChild(f.el);
        f.draw(f.el);
      }).catch(function () { f.failed = true; place(); });
    });
  }

  /* The figures section is drawn by figcards.js from figures-data.js, both loaded by the page before
     this file. If either did not arrive, each is asked for once more (by the page's own tagged address);
     if the section still could not be drawn, one line in its place says so. */
  var cardsFailed = false;
  function pageScript(file) {
    var s = document.querySelector('script[src*="' + file + '"]');
    return s ? s.getAttribute('src') : file + V;
  }
  function cardsCheck() {
    if (window.MRI_FIGCARDS) return;
    setTimeout(function () {
      if (window.MRI_FIGCARDS) return;
      (window.MRI_FIGURES ? Promise.resolve() : script(pageScript('figures-data.js'), true))
        .then(function () { if (!window.MRI_FIGCARDS) return script(pageScript('figcards.js'), true); })
        .catch(function () { })
        .then(function () { if (!window.MRI_FIGCARDS) { cardsFailed = true; place(); } });
    }, RETRY_AFTER);
  }
  function cardsSorry() {
    var all = document.querySelectorAll('[data-mri-figcards]');
    for (var i = 0; i < all.length; i++) {
      var host = all[i];
      if (host.closest('x-dc') || host.querySelector('[data-mri-embed-failed]')) continue;
      var p = document.createElement('p');
      p.setAttribute('data-mri-embed-failed', '');
      p.setAttribute('role', 'status');
      p.style.cssText = FAILED_LOOK + ';padding:72px 24px;text-align:center';
      p.textContent = CARDS_FAILED;
      host.appendChild(p);
    }
  }

  function start() {
    cardsCheck();                                         // the page runs its scripts in order: figcards.js has run, or failed, by now
    place();
    new MutationObserver(place).observe(document.body, { childList: true, subtree: true });
    FIGURES.forEach(function (f) {                        // a phone turned on its side, or a window made wider
      if (f.not && f.not.addEventListener) f.not.addEventListener('change', place);
    });
  }
  if (document.body) start();
  else document.addEventListener('DOMContentLoaded', start);
})();
