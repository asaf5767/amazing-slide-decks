// End-to-end: drive the studio in headless Chrome, then present the downloaded deck offline.
// The Claude author is the stand-in tests/fake_claude.py, so no model is called.
//   node slidestudio/tests/e2e.mjs [screenshot dir]
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, readdirSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import assert from 'node:assert/strict';

const repo = resolve(import.meta.dirname, '..', '..');
const fixture = join(repo, 'slidestudio', 'fixtures', 'pulse');
const temp = mkdtempSync(join(tmpdir(), 'slidestudio-e2e-'));
const shots = process.argv[2] || join(temp, 'shots');
const browser = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].find(existsSync);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const problems = [];

const studio = spawn(process.platform === 'win32' ? 'python' : 'python3', ['-X', 'utf8', '-m', 'slidestudio', '--no-open'],
  { cwd: repo, env: { ...process.env, SLIDESTUDIO_DATA: join(temp, 'data'), PYTHONIOENCODING: 'utf-8',
    SLIDESTUDIO_CLAUDE: join(repo, 'slidestudio', 'tests', 'fake_claude.py'), FAKE_CLAUDE_DELAY: '0.5' } });
let base = '';
studio.stdout.on('data', (d) => { const m = String(d).match(/http:\/\/127\.0\.0\.1:\d+\//); if (m) base = m[0]; });
const chrome = spawn(browser, ['--headless=new', '--no-first-run', '--disable-background-networking', '--remote-debugging-port=0', `--user-data-dir=${join(temp, 'profile')}`, 'about:blank'], { stdio: 'ignore' });
let ws;
try {
  for (let i = 0; i < 100 && !base; i++) await wait(100);
  assert.ok(base, 'studio did not start');
  let port;
  for (let i = 0; i < 80 && !port; i++) { try { port = readFileSync(join(temp, 'profile', 'DevToolsActivePort'), 'utf8').split('\n')[0]; } catch { await wait(125); } }
  const [page] = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).filter((p) => p.type === 'page');
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((ok) => (ws.onopen = ok));
  let seq = 0;
  const pending = new Map(), exceptions = [], requests = [];
  ws.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (m.id !== undefined) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.reject(new Error(JSON.stringify(m.error))) : p.ok(m.result); }
    else if (m.method === 'Runtime.exceptionThrown') exceptions.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
    else if (m.method === 'Network.requestWillBeSent') requests.push(m.params.request.url);
  };
  const send = (method, params = {}) => new Promise((ok, reject) => { const id = ++seq; pending.set(id, { ok, reject }); ws.send(JSON.stringify({ id, method, params })); });
  const js = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  };
  const until = async (expression, label, ms = 8000) => {
    for (let t = 0; t < ms; t += 100) { if (await js(expression)) return; await wait(100); }
    throw new Error(`timed out: ${label}`);
  };
  const VK = { ' ': 32, ArrowLeft: 37, ArrowRight: 39, Home: 36, End: 35 };
  const key = async (k) => { for (const type of ['keyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key: k, code: k === ' ' ? 'Space' : k, windowsVirtualKeyCode: VK[k], nativeVirtualKeyCode: VK[k] }); };
  const click = async (selector) => {
    const [x, y] = await js(`(() => { const r = document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`);
    for (const type of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
  };
  const shot = async (name) => { const { data } = await send('Page.captureScreenshot', { format: 'png' }); writeFileSync(join(shots, `${name}.png`), Buffer.from(data, 'base64')); };
  // Every visible text box stays on the slide and clear of every other text box.
  const LAYOUT = (doc) => `(() => { const d = ${doc};
    const visible = (e) => { for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const cs = d.defaultView.getComputedStyle(n); if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity < .5) return false; } return true; };
    const boxes = [...d.querySelectorAll('#stage *:not(desc, title)')].filter((e) => [...e.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim()) && visible(e))
      .map((e) => ({ e, r: e.getBoundingClientRect(), t: e.textContent.trim().slice(0, 30) }));
    const s = d.getElementById('stage').getBoundingClientRect(), out = [];
    for (const b of boxes) if (b.r.left < s.left - 1 || b.r.right > s.right + 1 || b.r.top < s.top - 1 || b.r.bottom > s.bottom + 1) out.push('outside slide: ' + b.t);
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], b = boxes[j]; if (a.e.contains(b.e) || b.e.contains(a.e)) continue;
      const w = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left), h = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
      if (w > 2 && h > 2) out.push('overlap: "' + a.t + '" with "' + b.t + '"'); }
    return out; })()`;
  const layout = async (label, doc = 'document') => { for (const p of await js(LAYOUT(doc))) problems.push(`${label}: ${p}`); };
  const frameDoc = (id) => `document.getElementById('${id}').contentDocument`;
  const frameDeck = (id) => `document.getElementById('${id}').contentWindow.SlideDeck`;

  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable'); await send('DOM.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'no-preference' }] });
  const { mkdirSync } = await import('node:fs'); mkdirSync(shots, { recursive: true });

  // 1. Drop the sample files through the real file input.
  await send('Page.navigate', { url: base });
  await until(`!document.getElementById('start').hidden`, 'start screen');
  const files = readdirSync(fixture).filter((f) => !f.endsWith('.json')).map((f) => join(fixture, f));
  const { root } = await send('DOM.getDocument');
  const { nodeId } = await send('DOM.querySelector', { nodeId: root.nodeId, selector: '#pick' });
  await send('DOM.setFileInputFiles', { nodeId, files });
  await until(`document.querySelectorAll('#chosen li').length === ${files.length}`, 'files listed');
  await until(`document.querySelector('input[name="author"][value="claude"]').checked && !document.querySelector('input[name="author"][value="claude"]').disabled`, 'Claude offered');
  assert.match(await js(`document.getElementById('privacy').textContent`), /^Claude יקרא עותק טקסט/);
  await shot('1-start');
  await click('#go');

  // 2. Claude works in the background; the board shows what it is really doing.
  await until(`!document.getElementById('job').hidden && [...document.querySelectorAll('#job-events li span')].some((e) => e.textContent === 'מסתכל על start-screen-may.png')`, 'live progress');
  assert.equal(await js(`document.getElementById('board-grid').hidden`), true);
  await shot('2-claude-working');

  // The storyboard: beats with sources, what the studio could not verify, flags, files read, and the chart preview.
  await until(`!document.getElementById('board').hidden && document.querySelectorAll('.beat').length`, 'storyboard', 20000);
  assert.equal(await js(`document.querySelector('.author-tag').textContent`), 'נכתב על ידי Claude ונבדק מול הקבצים');
  assert.equal(await js(`document.querySelectorAll('.beat').length`), 4);
  assert.equal(await js(`document.querySelectorAll('.beat[data-kind="list"] .warnings li').length`), 1);
  assert.equal(await js(`document.querySelector('.beat[data-kind="list"] .unverified').textContent`), 'לא נמצא בקובץ');
  assert.equal(await js(`document.querySelectorAll('.beat[data-kind="trend"] .warnings').length`), 0);
  assert.equal(await js(`document.getElementById('purpose').value`), 'לעזור לצוות ההנהלה להחליט אם להרחיב את Pulse לכל החברה');
  assert.deepEqual(await js(`[...document.querySelectorAll('.flags .claim')].map((e) => e.textContent)`), ['המסך החדש הכפיל את השימוש', 'NPS עלה ל־62 לפי הסקר האחרון']);
  assert.equal(await js(`document.querySelector('.files .unread .name').textContent`), 'nps-survey-scan.pdf');
  assert.match(await js(`document.querySelector('.beat[data-kind="trend"] q').textContent`), /^ינואר 18.*יוני 43$/);
  await until(`${frameDeck('preview')} && ${frameDoc('preview')}.body.dataset.ready === '1'`, 'preview ready');
  await wait(3200);
  await shot('2-board');
  await layout('Preview trend', frameDoc('preview'));
  for (const step of [1, 2]) {
    await click('#p-next'); await wait(1800);
    assert.equal(await js(`${frameDeck('preview')}.beat`), step);
    await layout(`Preview step ${step}`, frameDoc('preview'));
  }
  await shot('3-board-jump');

  // Edit one beat, then approve.
  await js(`(() => { const i = document.querySelector('input[data-beat="b2"]'); i.value = 'השימוש ב־Pulse עלה פי 2.4'; i.dispatchEvent(new Event('change')); })()`);
  await until(`document.querySelector('.beat[data-kind="trend"] .saved').textContent === 'נשמר'`, 'beat saved');
  await click('#approve');
  await until(`!document.getElementById('deck').hidden && document.querySelectorAll('#rail li').length === 4`, 'deck built');

  // 3. A focused edit changes only that slide.
  const before = await js(`fetch('/api/projects/' + location.hash.split('/')[2]).then((r) => r.json()).then((p) => p.deck.slides)`);
  assert.equal(before[1].headline, 'השימוש ב־Pulse עלה פי 2.4');
  await click('#rail li:nth-child(3) .pick');
  await until(`document.querySelector('#edit [name="headline"]')?.value === 'במאי משתמשים חדשים קיבלו מסך התחלה'`, 'slide 3 form');
  assert.equal(await js(`document.querySelector('#edit [name="highlight"]').checked`), true);
  await js(`(() => { document.querySelector('#edit [name="headline"]').value = 'במאי הוספנו מסך התחלה'; document.querySelector('#edit [type="submit"]').click(); })()`);
  await until(`document.getElementById('toast').textContent.startsWith('השקף נשמר')`, 'slide saved');
  const after = await js(`fetch('/api/projects/' + location.hash.split('/')[2]).then((r) => r.json()).then((p) => p.deck.slides)`);
  assert.equal(after[2].headline, 'במאי הוספנו מסך התחלה');
  assert.deepEqual(after.filter((_, n) => n !== 2), before.filter((_, n) => n !== 2));
  await until(`${frameDoc('slide-view')}?.body?.dataset.ready === '1' && ${frameDoc('slide-view')}.querySelector('h2').textContent === 'במאי הוספנו מסך התחלה'`, 'edited slide shown');
  await wait(2600);
  await shot('4-deck-editor');
  const external = requests.filter((u) => /^https?:/.test(u) && !u.startsWith(base));
  assert.deepEqual(external, [], 'the studio makes no outside requests');

  // 4. Download the deck, stop the studio, and present it offline from the file.
  const html = await js(`fetch(document.getElementById('download').href).then((r) => r.text())`);
  const deckFile = join(temp, 'deck.html');
  writeFileSync(deckFile, html);
  studio.kill();
  await wait(300);
  await send('Network.emulateNetworkConditions', { offline: true, latency: 0, downloadThroughput: 0, uploadThroughput: 0 });
  await send('Emulation.setDeviceMetricsOverride', { width: 1600, height: 960, deviceScaleFactor: 1, mobile: false });
  requests.length = 0;
  await send('Page.navigate', { url: pathToFileURL(deckFile).href });
  await until(`document.body.dataset.ready === '1'`, 'offline deck ready');
  const total = await js(`SlideDeck.beats`);
  assert.equal(total, 6, 'title, three trend steps, evidence, list');
  await wait(2600); await shot('5-stage-0-title');
  await layout('Stage beat 0');
  // Bidi: in "Pulse: חצי שנה ראשונה" the colon must sit between "Pulse" and the Hebrew (to its left).
  const bidi = await js(`(() => {
    const word = [...document.querySelectorAll('.k-title .w')].find((w) => w.textContent === 'Pulse:');
    const node = word.firstChild, range = document.createRange();
    range.setStart(node, 0); range.setEnd(node, 5); const latin = range.getBoundingClientRect();
    range.setStart(node, 5); range.setEnd(node, 6); const colon = range.getBoundingClientRect();
    const hebrew = [...document.querySelectorAll('.k-title .w')].find((w) => w.textContent === 'חצי').getBoundingClientRect();
    return { colonLeftOfLatin: colon.right <= latin.left + 1, hebrewLeftOfColon: hebrew.right <= colon.left + 1 };
  })()`);
  assert.deepEqual(bidi, { colonLeftOfLatin: true, hebrewLeftOfColon: true }, 'title reads Pulse, colon, then Hebrew');
  const midShots = { 1: 1300, 4: 700 };
  for (let b = 1; b < total; b++) {
    await key('ArrowRight');
    if (midShots[b]) { await wait(midShots[b]); await shot(`5-stage-${b}-mid`); }
    await wait(3200);
    assert.equal(await js(`SlideDeck.beat`), b);
    await shot(`5-stage-${b}`);
    await layout(`Stage beat ${b}`);
  }
  assert.equal(await js(`document.querySelector('.k-evidence h2').textContent`), 'במאי הוספנו מסך התחלה');
  await key('ArrowLeft'); await key('ArrowLeft');
  assert.equal(await js(`SlideDeck.beat`), total - 3);
  assert.equal(await js(`SlideDeck.running.size`), 0, 'going back leaves no animation running');
  await click('.seg button[lang="en"]'); // Quiet
  await key('Home');
  for (let b = 0; b < total; b++) {
    if (b) await key('ArrowRight');
    await wait(600);
    await shot(`6-quiet-${b}`);
    await layout(`Quiet beat ${b}`);
  }
  await js(`[...document.querySelectorAll('.tools button')].find((b) => b.textContent === 'הפחתת תנועה').click()`);
  assert.equal(await js(`document.getElementById('stage').dataset.motion`), 'reduce');
  await key('Home');
  for (let b = 0; b < total; b++) { if (b) await key('ArrowRight'); assert.equal(await js(`document.getAnimations().length`), 0, `no motion at beat ${b}`); }
  assert.deepEqual(requests.filter((u) => /^https?:/.test(u)), [], 'the deck makes no network requests');
  assert.deepEqual(exceptions, []);
  if (problems.length) { console.log('LAYOUT PROBLEMS:\n' + problems.join('\n')); process.exitCode = 1; }
  else console.log(`PASS: upload → storyboard (sources, flags, preview) → beat edit → approve → one-slide edit → offline deck, ${total} beats in Stage, Quiet and reduced motion, no overlapping text, no network.`);
} finally {
  console.log(`Screenshots: ${shots}`);
  ws?.close();
  chrome.kill();
  studio.kill();
  if (!process.argv[2]) { /* keep temp screenshots for inspection */ }
}
