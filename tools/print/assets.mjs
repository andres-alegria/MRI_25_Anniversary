// Print assets for the MRI 25 book: every vector drawing the page shows, as PDF for InDesign.
//   node tools/print/assets.mjs [clips|plates|logo|figures|timeline|observatories|hazards|glaciers]
import { chrome, sleep } from './cdp.mjs';
import { readFileSync, writeFileSync, mkdtempSync, existsSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join, extname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
const R = resolve(fileURLToPath(import.meta.url), '../../..') + '/';            // the repository
const OUT = process.env.HOME + '/Desktop/Chambas/2026_07_MRI_Book/Print_Edition/Links/';
const WEB = mkdtempSync(join(tmpdir(), 'mri25-figs-')) + '/';                  // the figure harness pages

// a small local server: /repo/… is the repository, everything else the harness pages
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2' };
const server = createServer((req, res) => {
  const p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  const f = p.startsWith('/repo/') ? join(R, p.slice(6)) : join(WEB, p.slice(1));
  if (!existsSync(f)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': TYPES[extname(f)] || 'application/octet-stream' }); res.end(readFileSync(f));
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const HOST = `http://127.0.0.1:${server.address().port}`;
const want = process.argv.slice(2);
const page = (w, h) => `<style>@page{size:${w}px ${h}px;margin:0}html,body{margin:0;background:transparent}svg{display:block;width:${w}px;height:${h}px}</style>`;
const sized = s => { const m = /viewBox="0 0 ([\d.]+) ([\d.]+)"/.exec(s); return [+m[1], +m[2]]; };

await chrome(async ({ size, html, go, pdf, run, until, errors }) => {
  // 1. the 25 zoom clips, light theme, filed by the story's own number
  if (!want.length || want.includes('clips')) for (let n = 1; n <= 25; n++) {
    const id = String(n).padStart(2, '0'), svg = readFileSync(R + `art/clips/story-${id}-light.svg`, 'utf8'), [w, h] = sized(svg);
    await size(w, h); await html(page(w, h) + svg); await pdf(OUT + `clips/story-${id}.pdf`, w, h);
  }
  // 2. the plate: night version for the cover, day version with the route and the numbered stops for the journey map
  if (!want.length || want.includes('plates')) {
    const dark = readFileSync(R + 'art/range-dark-bare.svg', 'utf8'), [w, h] = sized(dark);
    await size(w, h); await html(page(w, h) + dark); await pdf(OUT + 'art/plate-dark.pdf', w, h);
    const light = readFileSync(R + 'art/range-light-bare.svg', 'utf8');
    const route = JSON.parse(readFileSync(R + 'art/route.json', 'utf8')), c = route.light;
    const st = JSON.parse(readFileSync(R + 'art/stations.json', 'utf8')).stations, RISE = 46;   // RISE: marker height above its foot, as CLIMB.markerRise in ascent.js
    // adjust the map's route and marker look here (the page's own values, from ascent.css and route.json)
    let over = `<g id="Route"><path d="${route.d}" fill="none" stroke="${c.casing}" stroke-width="7" stroke-opacity=".75" stroke-linecap="round" stroke-linejoin="round"/>` +
      `<path d="${route.d}" fill="none" stroke="${c.line}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/></g><g id="Stops">`;
    for (const s of st) {
      const cy = s.anchor_y - RISE;
      over += `<line x1="${s.anchor_x}" y1="${s.anchor_y}" x2="${s.anchor_x}" y2="${cy + 24}" stroke="${c.leader}" stroke-width="1.6" stroke-opacity=".8"/>` +
        `<circle cx="${s.anchor_x}" cy="${s.anchor_y}" r="3.5" fill="${c.leader}"/>` +
        `<circle cx="${s.anchor_x}" cy="${cy}" r="24" fill="${c.fill}" stroke="${c.ring}" stroke-width="3"/>` +
        `<text x="${s.anchor_x}" y="${cy + 8}" text-anchor="middle" style="font:700 22px 'Open Sans'" fill="${c.text}">${s.order}</text>`;
    }
    over += '</g>';
    await html(page(w, h) + light.replace(/<\/svg>\s*$/, over + '</svg>')); await pdf(OUT + 'art/journey-map.pdf', w, h);
    await html(page(w, h) + light); await pdf(OUT + 'art/plate-light.pdf', w, h);
  }
  // 3. the anniversary logo, both colours
  if (!want.length || want.includes('logo')) for (const t of ['white', 'blue']) {
    const svg = readFileSync(R + `images/mri-25-logo-${t}.svg`, 'utf8'), m = /viewBox="([\d.\s]+)"/.exec(svg)[1].split(/\s+/).map(Number);
    const w = m[2] * 4, h = m[3] * 4;
    await size(w, h); await html(page(w, h) + svg.replace('<svg ', `<svg width="${w}" height="${h}" `)); await pdf(OUT + `art/mri-25-logo-${t}.pdf`, w, h);
  }
  // 4. the four data visualizations, light theme, drawn at a width that keeps their type readable in print
  const FIGS = { timeline: ['timeline-content.js', 'timeline-data.js', 'timeline.js', 'MRITimeline'],
    observatories: ['observatories-content.js', 'observatories-data.js', 'observatories.js', 'MRIObservatories'],
    hazards: ['hazards-content.js', 'hazards-data.js', 'hazards-geo.js', 'hazards.js', 'MRIHazards'],
    glaciers: ['glaciers-content.js', 'glaciers-data.js', 'glaciers-map.js', 'glaciers.js', 'MRIGlaciers'] };
  const W = 820;                                     // adjust: drawing width in CSS px (174 mm of text width → 13 px type ≈ 8 pt)
  for (const [name, files] of Object.entries(FIGS)) {
    if (want.length && !want.includes('figures') && !want.includes(name)) continue;
    const api = files.pop();
    await size(W, 1200, 4);
    await go('about:blank');
    const doc = `<!doctype html><html data-theme="light"><head><meta charset="utf-8"><base href="${HOST}/repo/">
<link rel="stylesheet" href="fonts/fonts.css"><link rel="stylesheet" href="figures/${name}/${name}.css">
<style>:root{--mri-ground:#fafaf8;--mri-panel:#ffffff;--mri-frame:#f6f2e8;--mri-line:#dcdcd4;--mri-text:#2b2721;--mri-text-dim:#5f5f58;--mri-accent:#0067b2;--mri-marker-dim:#b3b3aa;--mri-tag-climate:#b05837}
html,body{margin:0;background:#fff;color:#2b2721;font-family:Jost,system-ui,sans-serif}#fig{width:${W}px}
/* print: the web's fold-out panels and zoom buttons have no use on paper */
#fig details, #fig .mob-zoombox, #fig .mob-zoom {display:none !important}</style></head>
<body><div id="fig"></div>${files.map(f => `<script src="figures/${name}/${f}"></script>`).join('')}</body></html>`;
    writeFileSync(WEB + `fig-${name}.html`, doc);
    await go(`${HOST}/fig-${name}.html?t=${Date.now()}`);
    await until(`!!window.${api} && document.fonts.status === 'loaded'`);
    await run(`window.${api}.mount(document.getElementById('fig')), 1`);
    await sleep(2500);
    await run(`[...document.querySelectorAll('#fig button')].filter(b => ['+', '−', '↺'].includes(b.textContent.trim())).forEach(b => b.parentElement.style.display = 'none'), 1`);
    await run(`(window.gsap && gsap.globalTimeline.progress(1)), document.getAnimations().forEach(a => { try { a.finish(); } catch (e) {} }), 1`);
    await sleep(800);
    const h = await run(`Math.ceil(document.getElementById('fig').getBoundingClientRect().height)`);
    await run(`(() => { const s = document.createElement('style'); s.textContent = '@page{size:${W}px ' + ${h} + 'px;margin:0}'; document.head.appendChild(s); return 1; })()`);
    await pdf(OUT + `figures/fig-${name}.pdf`, W, h);
    console.log(name, W + 'x' + h);
  }
});
server.close();
