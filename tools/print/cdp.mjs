// minimal headless-Chrome helper: open a page, print it to PDF or take a picture
import { spawn } from 'node:child_process';
import { writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
export const sleep = ms => new Promise(r => setTimeout(r, ms));
export async function chrome(fn, { dir = join(tmpdir(), 'mri25-chrome-') } = {}) {
  const PORT = 9300 + Math.floor(Math.random() * 600), PROF = dir + PORT;
  const ch = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', `--remote-debugging-port=${PORT}`,
    `--user-data-dir=${PROF}`, '--hide-scrollbars', '--no-first-run', '--no-default-browser-check', '--force-color-profile=srgb', 'about:blank'], { stdio: 'ignore' });
  try {
    let t = [];
    for (let i = 0; i < 100; i++) { try { t = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); if (t.some(x => x.type === 'page')) break; } catch {} await sleep(200); }
    const ws = new WebSocket(t.find(x => x.type === 'page').webSocketDebuggerUrl);
    await new Promise(r => ws.addEventListener('open', r, { once: true }));
    let id = 0; const pending = new Map(), ls = new Set(), errors = [];
    ws.addEventListener('message', e => { const m = JSON.parse(e.data);
      if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.rej(new Error(JSON.stringify(m.error))) : p.res(m.result); }
      else if (m.method) ls.forEach(f => f(m)); });
    const send = (method, params = {}) => new Promise((res, rej) => { const i = ++id; pending.set(i, { res, rej }); ws.send(JSON.stringify({ id: i, method, params })); });
    const run = async x => { const r = await send('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true });
      if (r.exceptionDetails) throw new Error(x.slice(0, 200) + ' -> ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text)); return r.result.value; };
    const until = async (x, ms = 30000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { if (await run(x)) return; await sleep(150); } throw new Error('timeout ' + x); };
    ls.add(m => { if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
      if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errors.push(m.params.args.map(a => a.value || a.description).join(' '));
      if (m.method === 'Network.responseReceived' && m.params.response.status >= 400) errors.push(m.params.response.status + ' ' + m.params.response.url); });
    await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
    const size = (w, h, dpr = 1) => send('Emulation.setDeviceMetricsOverride', { width: Math.ceil(w), height: Math.ceil(h), deviceScaleFactor: dpr, mobile: false });
    const go = async url => { const loaded = new Promise(r => { const f = m => { if (m.method === 'Page.loadEventFired') { ls.delete(f); r(); } }; ls.add(f); });
      await send('Page.navigate', { url }); await loaded; };
    const html = async doc => { const { frameTree } = await send('Page.getFrameTree');
      await send('Page.setDocumentContent', { frameId: frameTree.frame.id, html: doc }); await sleep(300); };
    // the page is printed at its CSS size: @page must say it
    const pdf = async (out, w, h) => { const r = await send('Page.printToPDF', { printBackground: true, preferCSSPageSize: true,
      marginTop: 0, marginBottom: 0, marginLeft: 0, marginRight: 0, paperWidth: w / 96, paperHeight: h / 96 });
      writeFileSync(out, Buffer.from(r.data, 'base64')); };
    const png = async (out, clip) => { const r = await send('Page.captureScreenshot', Object.assign({ format: 'png' }, clip ? { clip: Object.assign({ scale: 1 }, clip) } : {}));
      writeFileSync(out, Buffer.from(r.data, 'base64')); };
    await fn({ send, run, until, size, go, html, pdf, png, errors });
    if (errors.length) console.log('page errors:', errors);
    ws.close();
  } finally { ch.kill(); await sleep(400); rmSync(PROF, { recursive: true, force: true }); }
}
