/* ---------------------------------------------------------------------------
   MRI 25th Anniversary — "About this publication" and the Credits pop-up
   ---------------------------------------------------------------------------
   Draws the About text (about-data.js) into the empty host the page renders
   ([data-mri-about]), with a "Credits" link under it. The link opens the
   credits in the same pop-up a story's "Bibliography" link opens: the dialog
   reuses the bibliography's own classes from ascent.css (.climb-bibdlg,
   .climb-bibpage, .climb-bib-close, html.climb-lock), so the two look and
   behave alike; about.css adds only what the credits need on top. Esc, the
   close button or the backdrop closes it, and focus returns to the link.
   Like figcards.js, it sits outside the page bundle.
--------------------------------------------------------------------------- */
(function () {
  'use strict';

  var me = document.currentScript;
  var tag = (me && /[?&]v=([^&#]+)/.exec(me.src)) || null;
  var V = tag ? '?v=' + tag[1] : '';
  var A = window.MRI_ABOUT;
  if (!A || window.MRI_ABOUT_DRAWN) return;
  window.MRI_ABOUT_DRAWN = true;
  function el(t, cls, html) { var e = document.createElement(t); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }

  var l = document.createElement('link');
  l.rel = 'stylesheet'; l.href = 'about.css' + V;
  document.head.appendChild(l);

  /* ----- the section's text, and the link to the credits ----- */
  var root = el('div', 'mri-about');
  A.ABOUT_PARAGRAPHS.forEach(function (p) { root.appendChild(el('p', null, p)); });
  var link = el('button', 'mri-credits-open', A.CREDITS_LINK);
  link.type = 'button'; link.setAttribute('aria-haspopup', 'dialog');
  root.appendChild(el('p', 'mri-credits-row')).appendChild(link);

  /* ----- the pop-up, made on the first click ----- */
  var dlg = null;
  function build() {
    dlg = el('dialog', 'climb-bibdlg mri-credits');
    dlg.setAttribute('aria-labelledby', 'mri-credits-title');
    dlg.innerHTML = '<div class="climb-bibpage">' +
      '<button type="button" class="climb-bib-close" aria-label="Close the credits">×</button>' +
      '<h2 id="mri-credits-title">' + A.CREDITS_TITLE + '</h2>' +
      A.CREDITS.map(function (g) {
        return '<section><h3>' + g.h + '</h3>' + g.p.map(function (x) { return '<p>' + x + '</p>'; }).join('') + '</section>';
      }).join('') + '</div>';
    dlg.querySelector('.climb-bib-close').addEventListener('click', function () { dlg.close(); });
    dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });   // a click on the backdrop
    dlg.addEventListener('close', function () {
      document.documentElement.classList.remove('climb-lock');
      link.focus({ preventScroll: true });
    });
    document.body.appendChild(dlg);
  }
  link.addEventListener('click', function () {
    if (!dlg) build();
    document.documentElement.classList.add('climb-lock');
    dlg.showModal();
    dlg.scrollTop = 0;
  });

  /* ----- placing it: a host counts once the page has drawn it (see embeds.js) ----- */
  function hostOf() {
    var all = document.querySelectorAll('[data-mri-about]');
    for (var i = 0; i < all.length; i++) if (!all[i].closest('x-dc')) return all[i];
    return null;
  }
  function place() {
    var host = hostOf();
    if (host && root.parentNode !== host) host.appendChild(root);
  }
  function go() { place(); new MutationObserver(place).observe(document.body, { childList: true, subtree: true }); }
  if (document.body) go(); else document.addEventListener('DOMContentLoaded', go);
})();
