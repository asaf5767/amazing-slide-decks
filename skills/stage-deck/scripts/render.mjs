// Render every click of a built deck in headless Chrome, offline, and check the layout.
//
//   node render.mjs <deck.html> [--out <folder>] [--modes stage,quiet] [--no-motion]
//
// For each mode it saves one screenshot per click (the settled end state), a mid-motion frame
// per click in Stage, and overview-<mode>.png with every click on one sheet. It fails (exit 1)
// when visible text overlaps other text, leaves the slide, or is clipped; when an image or the
// font did not load; or when the page throws. Look at the screenshots: passing is the floor.
// Needs Node 22+ and Chrome, Edge or Chromium (set CHROME_PATH if it is not found).
import { spawn, execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const args = process.argv.slice(2);
const opt = (name, fallback) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : fallback; };
const deckPath = args.find((a, i) => !a.startsWith('--') && !['--out', '--modes'].includes(args[i - 1]));
if (!deckPath || !existsSync(deckPath)) { console.error('Usage: node render.mjs <deck.html> [--out folder] [--modes stage,quiet] [--no-motion]'); process.exit(2); }
if (typeof WebSocket === 'undefined') { console.error('Needs Node 22 or newer (built-in WebSocket).'); process.exit(2); }
const out = resolve(opt('--out', join(resolve(deckPath, '..'), `${basename(deckPath, '.html')}-render`)));
const modes = opt('--modes', 'stage,quiet').split(',').filter((m) => m === 'stage' || m === 'quiet');
const motionFrames = !args.includes('--no-motion');
mkdirSync(out, { recursive: true });

function findBrowser() {
  if (process.env.CHROME_PATH && existsSync(process.env.CHROME_PATH)) return process.env.CHROME_PATH;
  const known = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/Applications/Chromium.app/Contents/MacOS/Chromium'].find(existsSync);
  if (known) return known;
  for (const name of ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge']) {
    try { return execFileSync('which', [name], { encoding: 'utf8' }).trim(); } catch { /* next */ }
  }
  return null;
}
const browser = findBrowser();
if (!browser) { console.error('No Chrome, Edge or Chromium found. Set CHROME_PATH.'); process.exit(2); }

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = mkdtempSync(join(tmpdir(), 'stage-deck-render-'));
const chrome = spawn(browser, ['--headless=new', '--no-first-run', '--no-default-browser-check', '--disable-background-networking',
  '--disable-component-update', '--hide-scrollbars', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });
let ws;
const problems = [], exceptions = [], requests = [];
try {
  let port;
  for (let i = 0; i < 120 && !port; i++) { try { port = readFileSync(join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0]; } catch { await wait(100); } }
  if (!port) throw new Error('Chrome did not start');
  const [page] = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).filter((p) => p.type === 'page');
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((ok, fail) => { ws.onopen = ok; ws.onerror = fail; });
  let seq = 0;
  const pending = new Map();
  ws.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (m.id !== undefined) { const p = pending.get(m.id); pending.delete(m.id); if (p) m.error ? p.reject(new Error(JSON.stringify(m.error))) : p.ok(m.result); }
    else if (m.method === 'Runtime.exceptionThrown') exceptions.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
    else if (m.method === 'Network.requestWillBeSent') requests.push(m.params.request.url);
  };
  const send = (method, params = {}) => new Promise((ok, reject) => { const id = ++seq; pending.set(id, { ok, reject }); ws.send(JSON.stringify({ id, method, params })); });
  const js = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  };
  const shot = async () => (await send('Page.captureScreenshot', { format: 'png', clip: { x: 0, y: 0, width: 1600, height: 900, scale: 1 } })).data;

  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
  await send('Network.emulateNetworkConditions', { offline: true, latency: 0, downloadThroughput: 0, uploadThroughput: 0 });
  await send('Emulation.setDeviceMetricsOverride', { width: 1600, height: 900, deviceScaleFactor: 1, mobile: false });
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'no-preference' }] });
  await send('Page.navigate', { url: pathToFileURL(resolve(deckPath)).href + '#stage' });
  for (let i = 0; i < 100; i++) { if (await js(`document.body?.dataset.ready === '1'`).catch(() => false)) break; await wait(100); }
  if (!(await js(`document.body.dataset.ready === '1'`))) throw new Error('the deck did not finish loading');
  // The slide fills the window: hide the presenter controls so screenshots show only the slide.
  await js(`(() => { document.querySelector('.tools').style.display = 'none'; document.body.style.gridTemplateRows = '1fr'; window.dispatchEvent(new Event('resize')); })()`);
  await wait(200);
  if (!(await js(`document.fonts.check('800 40px Heebo')`))) problems.push('the Heebo font did not load');

  // Every visible text box must stay on the slide, inside its frame, and clear of every other text box.
  const LAYOUT = `(() => {
    const visible = (e) => { for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const cs = getComputedStyle(n); if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity < .5) return false; } return true; };
    const boxes = [...document.querySelectorAll('#stage .slide.on *:not(desc, title)')].filter((e) => [...e.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim()) && visible(e))
      .map((e) => ({ e, r: e.getBoundingClientRect(), t: e.textContent.trim().replace(/\\s+/g, ' ').slice(0, 40) }));
    const s = document.getElementById('stage').getBoundingClientRect(), k = s.width / 1920, out = [];
    const safe = { left: s.left + 60 * k, right: s.right - 60 * k, top: s.top + 30 * k, bottom: s.bottom - 20 * k };
    for (const b of boxes) {
      if (b.r.left < safe.left - 1 || b.r.right > safe.right + 1 || b.r.top < safe.top - 1 || b.r.bottom > safe.bottom + 1) out.push('text outside the safe area: "' + b.t + '"');
      if (b.e.scrollWidth > b.e.clientWidth + 2 && getComputedStyle(b.e).overflow !== 'visible') out.push('text clipped: "' + b.t + '"');
    }
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], b = boxes[j]; if (a.e.contains(b.e) || b.e.contains(a.e)) continue;
      const w = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left), h = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
      if (w > 2 && h > 2) out.push('text overlaps: "' + a.t + '" / "' + b.t + '"');
    }
    for (const img of document.querySelectorAll('#stage .slide.on img')) if (!img.complete || !img.naturalWidth) out.push('image did not load');
    const frames = [...document.querySelectorAll('#stage .slide.on .frame, #stage .slide.on .story, #stage .slide.on .plot, #stage .slide.on .rows, #stage .slide.on .pair')].map((e) => e.getBoundingClientRect());
    for (let i = 0; i < frames.length; i++) for (let j = i + 1; j < frames.length; j++) {
      const a = frames[i], b = frames[j];
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (w > 4 && h > 4 && !(a.left >= b.left && a.right <= b.right && a.top >= b.top && a.bottom <= b.bottom) && !(b.left >= a.left && b.right <= a.right && b.top >= a.top && b.bottom <= a.bottom)) out.push('two content blocks overlap');
    }
    // Latin words next to each other must read left to right (the second sits right of the first),
    // also when each word is its own element, as in animated headlines.
    for (const blk of document.querySelectorAll('#stage .slide.on *')) {
      const leaves = []; const walk = (x) => { for (const c of x.childNodes) { if (c.nodeType === 3) { if (c.textContent.trim()) leaves.push(c); } else if (c.nodeType === 1 && visible(c)) walk(c); } };
      walk(blk);
      const latin = (t) => /^[A-Za-z][A-Za-z0-9'-]*[:;,.!?]?$/.test(t.textContent.trim());
      for (let i = 0; i + 1 < leaves.length; i++) {
        if (!latin(leaves[i]) || !latin(leaves[i + 1])) continue;
        const rect = (n) => { const rg = document.createRange(); rg.selectNodeContents(n); return rg.getBoundingClientRect(); };
        const p = rect(leaves[i]), q = rect(leaves[i + 1]);
        if (p.width && q.width && Math.abs(p.top - q.top) < p.height / 2 && q.left < p.left - 1) out.push('Latin words read right to left: "' + leaves[i].textContent.trim() + ' ' + leaves[i + 1].textContent.trim() + '"');
      }
    }
    return out;
  })()`;

  const beats = await js('SlideDeck.beatsOf()');
  const report = { deck: resolve(deckPath), beats: beats.length, modes: {}, problems };
  for (const mode of modes) {
    const sheet = [];
    await js(`SlideDeck.setMode('${mode}')`);
    for (let b = 0; b < beats.length; b++) {
      const label = `${mode}-${String(b + 1).padStart(2, '0')}`;
      const { slide, step, kind } = beats[b];
      const name = `slide ${slide + 1}${step ? ` step ${step + 1}` : ''} (${kind}, ${mode})`;
      if (motionFrames && mode === 'stage') {
        // Arrive at this click the way a presenter does, and catch the motion in flight.
        await js(`(() => { SlideDeck.setMotion(false); SlideDeck.go(${Math.max(0, b - 1)}); SlideDeck.setMotion(true); ${b === 0 ? 'SlideDeck.replay();' : `SlideDeck.go(${b});`} })()`);
        await wait(650);
        writeFileSync(join(out, `${label}-mid.png`), Buffer.from(await shot(), 'base64'));
      }
      await js(`(() => { SlideDeck.setMotion(false); SlideDeck.go(${b}); })()`);
      await wait(120);
      const png = await shot();
      writeFileSync(join(out, `${label}.png`), Buffer.from(png, 'base64'));
      sheet.push({ png, name });
      for (const p of await js(LAYOUT)) problems.push(`${name}: ${p}`);
    }
    // One sheet with every click, to review the whole deck at a glance.
    const tiles = sheet.map((t) => `<figure><img src="data:image/png;base64,${t.png}"><figcaption>${t.name}</figcaption></figure>`).join('');
    const doc = `<!doctype html><meta charset="utf-8"><style>body{margin:0;padding:16px;background:#222;display:grid;grid-template-columns:repeat(3,520px);gap:14px;font:14px Arial;color:#ddd}figure{margin:0}img{width:520px;display:block}figcaption{padding:4px 0}</style>${tiles}`;
    const sheetFile = join(profile, `sheet-${mode}.html`);
    writeFileSync(sheetFile, doc);
    await send('Emulation.setDeviceMetricsOverride', { width: 1620, height: 900, deviceScaleFactor: 1, mobile: false });
    await send('Page.navigate', { url: pathToFileURL(sheetFile).href });
    await wait(400 + sheet.length * 30);
    const { data } = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true,
      clip: { x: 0, y: 0, width: 1620, height: await js('document.documentElement.scrollHeight'), scale: 1 } });
    writeFileSync(join(out, `overview-${mode}.png`), Buffer.from(data, 'base64'));
    report.modes[mode] = sheet.map((t, n) => ({ beat: n + 1, name: t.name, file: `${mode}-${String(n + 1).padStart(2, '0')}.png` }));
    await send('Emulation.setDeviceMetricsOverride', { width: 1600, height: 900, deviceScaleFactor: 1, mobile: false });
    await send('Page.navigate', { url: pathToFileURL(resolve(deckPath)).href + '#stage' });
    for (let i = 0; i < 100; i++) { if (await js(`document.body?.dataset.ready === '1'`).catch(() => false)) break; await wait(100); }
    await js(`(() => { document.querySelector('.tools').style.display = 'none'; document.body.style.gridTemplateRows = '1fr'; window.dispatchEvent(new Event('resize')); })()`);
    await wait(150);
  }
  for (const e of exceptions) problems.push(`page error: ${e.split('\n')[0]}`);
  for (const u of requests.filter((u) => /^https?:/.test(u))) problems.push(`network request (decks must be offline): ${u}`);
  writeFileSync(join(out, 'report.json'), JSON.stringify(report, null, 2));
  console.log(`Rendered ${beats.length} clicks x ${modes.join(' + ')} -> ${out}`);
  console.log(`Look at: ${modes.map((m) => `overview-${m}.png`).join(', ')}${motionFrames && modes.includes('stage') ? ', then the *-mid.png motion frames' : ''}`);
  if (problems.length) {
    console.log(`\n${problems.length} problem(s):`);
    for (const p of [...new Set(problems)]) console.log(`  - ${p}`);
    process.exitCode = 1;
  } else console.log('Layout check: no overlapping, clipped or off-slide text.');
} catch (error) {
  console.error(`Render failed: ${error.message}`);
  process.exitCode = 2;
} finally {
  ws?.close();
  chrome.kill();
  await wait(300);
  try { rmSync(profile, { recursive: true, force: true }); } catch { /* Chrome may still hold files on Windows */ }
}
