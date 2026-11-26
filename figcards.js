/* ---------------------------------------------------------------------------
   MRI 25th Anniversary — the summary figures, on demand
   ---------------------------------------------------------------------------
   Draws the figures section into the empty host the page renders
   ([data-mri-figcards]): the heading from figures-data.js and four quiet
   cards, each a still of its figure (figures/stills, made by
   tools/make-figure-stills.py). A card opens that figure live, full screen,
   with its introduction; only one interactive piece is ever on screen, and
   the page never changes height. Esc, the close button or the backdrop closes
   it, and focus returns to the card.

   The live figure itself is drawn by embeds.js, which mounts into any
   [data-mri-<embed>] host on the page: this file only puts that host in the
   dialog. Like embeds.js, it sits outside the page bundle.
--------------------------------------------------------------------------- */
(function () {
  'use strict';

  var me = document.currentScript;
  var tag = (me && /[?&]v=([^&#]+)/.exec(me.src)) || null;
  var V = tag ? '?v=' + tag[1] : '';
  var F = window.MRI_FIGURES;
  if (!F) return;
  var theme = function () { return document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark'; };
  function el(t, cls, html) { var e = document.createElement(t); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }

  var l = document.createElement('link');
  l.rel = 'stylesheet'; l.href = 'figcards.css' + V;
  document.head.appendChild(l);

  /* ----- the section ----- */
  var root = el('div', 'fc');
  root.appendChild(el('p', 'fc-eyebrow', F.FIGURES_EYEBROW));
  root.appendChild(el('h2', null, F.FIGURES_HEADING));
  root.appendChild(el('p', 'fc-stand', F.FIGURES_STANDFIRST));
  var grid = el('div', 'fc-grid'), stills = [];
  F.FIGURES.forEach(function (f, i) {
    var b = el('button', 'fc-card',
      '<span class="fc-still" aria-hidden="true"></span>' +
      '<span class="fc-body"><span class="fc-k">Figure ' + (i + 1) + ' · ' + f.title + '</span>' +
      '<span class="fc-h">' + f.subtitle + '</span><span class="fc-go">Explore the figure →</span></span>');   // adjust the card's words here
    b.type = 'button';
    b.setAttribute('aria-haspopup', 'dialog');
    b.addEventListener('click', function () { open(f, b); });
    stills.push([b.querySelector('.fc-still'), f.embed]);
    grid.appendChild(b);
  });
  root.appendChild(grid);
  function paint() {
    stills.forEach(function (s) { s[0].style.backgroundImage = 'url(figures/stills/' + s[1] + '-' + theme() + '.jpg' + V + ')'; });
  }
  paint();
  new MutationObserver(paint).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });

  /* ----- the dialog: outside the page bundle, so its re-renders never touch it ----- */
  var scrim = el('div', 'fc-scrim'), dlg = el('div', 'fc-dialog');
  scrim.hidden = dlg.hidden = true;
  dlg.setAttribute('role', 'dialog'); dlg.setAttribute('aria-modal', 'true'); dlg.setAttribute('aria-labelledby', 'fc-title');
  var close = el('button', 'fc-close', '×'); close.type = 'button'; close.setAttribute('aria-label', 'Close the figure');
  var body = el('div');
  dlg.append(close, body);
  var opener = null;

  function open(f, from) {
    opener = from;
    body.innerHTML =
      '<p class="fc-eyebrow">' + f.title + '</p><h2 id="fc-title">' + f.subtitle + '</h2>' +
      (f.intro ? '<p class="fc-intro">' + f.intro + '</p>' : '') +
      '<div data-mri-' + f.embed + '=""></div>' +
      (f.caption ? '<p class="fc-caption">' + f.caption + '</p>' : '');
    scrim.hidden = dlg.hidden = false;
    document.documentElement.classList.add('fc-lock');
    dlg.scrollTop = 0;
    requestAnimationFrame(function () { document.documentElement.classList.add('fc-open'); close.focus(); });
  }
  function shut() {
    if (dlg.hidden) return;
    document.documentElement.classList.remove('fc-open', 'fc-lock');
    body.innerHTML = '';                      // embeds.js keeps the figure and moves it in next time
    scrim.hidden = dlg.hidden = true;
    if (opener) opener.focus();
  }
  close.addEventListener('click', shut);
  scrim.addEventListener('click', shut);
  document.addEventListener('keydown', function (e) {
    if (dlg.hidden) return;
    if (e.key === 'Escape') { e.preventDefault(); shut(); }
    if (e.key === 'Tab') {                    // keep focus inside the open figure
      var f = dlg.querySelectorAll('button, a[href], input, select, [tabindex]:not([tabindex="-1"])');
      if (!f.length) return;
      var first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  });

  /* ----- placing it: a host counts once the page has drawn it (see embeds.js) ----- */
  function hostOf() {
    var all = document.querySelectorAll('[data-mri-figcards]');
    for (var i = 0; i < all.length; i++) if (!all[i].closest('x-dc')) return all[i];
    return null;
  }
  function place() {
    if (!scrim.isConnected && document.body) document.body.append(scrim, dlg);
    var host = hostOf();
    if (host && root.parentNode !== host) host.appendChild(root);
  }
  function go() { place(); new MutationObserver(place).observe(document.body, { childList: true, subtree: true }); }
  if (document.body) go(); else document.addEventListener('DOMContentLoaded', go);
})();
