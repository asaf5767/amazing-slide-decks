// Render the two synthetic Pulse screenshots and record where the first step sits.
//   node slidestudio/fixtures/make_screens.mjs
// Dev-only. recorded-vision.json stands in for what a vision model would report about
// these exact images (keyed by SHA-256); the sample author uses it only when hashes match.
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, writeFileSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const out = join(dirname(fileURLToPath(import.meta.url)), 'pulse');
const browsers = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', '/usr/bin/google-chrome', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'];
const browser = browsers.find(existsSync);

const css = `*{box-sizing:border-box}body{margin:0;width:1280px;height:820px;font-family:"Segoe UI",Arial,sans-serif;background:#fbfaff;color:#23183f}
.bar{height:56px;background:#ece8f6;display:flex;align-items:center;gap:9px;padding:0 22px;position:relative}.bar i{width:14px;height:14px;border-radius:50%;background:#b9afcf}
.url{position:absolute;left:50%;transform:translateX(-50%);width:460px;height:34px;border-radius:8px;background:#fbfaff;color:#5d5373;font-size:17px;display:grid;place-items:center}
.app{display:flex;height:764px}.side{width:250px;background:#f1edf9;padding:30px 18px}.logo{display:flex;align-items:center;gap:10px;font-size:26px;font-weight:700;padding:0 8px 28px}
.logo svg{width:40px;height:24px;color:#6746cb}.nav{font-size:20px;padding:12px;border-radius:9px;margin-bottom:6px;color:#3b3055}.nav.on{background:#e2d8fa;font-weight:650}
.main{flex:1;padding:52px 60px}.h{font-size:48px;font-weight:700}.lede{font-size:23px;color:#5d5373;margin-top:8px}
.steps{list-style:none;margin:40px 0 0;padding:0;display:grid;gap:18px}.step{height:92px;display:flex;align-items:center;gap:20px;padding:0 22px;border:2px solid #dcd5ec;border-radius:12px;background:#fff;font-size:26px;font-weight:600}
.step b{width:40px;height:40px;border-radius:50%;background:#ece6fb;display:grid;place-items:center;font-size:19px;color:#402d76}.btn{margin-left:auto;background:#6746cb;color:#fff;font-size:21px;font-weight:700;padding:12px 28px;border-radius:9px}
.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:22px;margin-top:40px}.card{height:170px;border:2px solid #dcd5ec;border-radius:12px;background:#fff;padding:22px;font-size:22px;font-weight:600}.card span{display:block;margin-top:10px;font-size:18px;font-weight:400;color:#5d5373}`;
const logo = '<svg viewBox="0 0 44 26"><path d="M1 15h9l5-12 8 19 6-10h14" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const shell = (nav, main) => `<!doctype html><html lang="en"><style>${css}</style><body><div class="bar"><i></i><i></i><i></i><span class="url">pulse.app</span></div>
<div class="app"><div class="side"><div class="logo">${logo}Pulse</div>${nav}</div><div class="main">${main}</div></div></body></html>`;
const screens = {
  'home-april.png': shell('<div class="nav on">Home</div><div class="nav">Projects</div><div class="nav">Library</div>',
    '<div class="h">Welcome back</div><div class="lede">Your recent projects</div><div class="cards"><div class="card">Q1 plan<span>Edited 3 days ago</span></div><div class="card">Hiring<span>Edited last week</span></div><div class="card">Budget<span>Edited last month</span></div></div>'),
  'start-screen-may.png': shell('<div class="nav on">Getting started</div><div class="nav">Home</div><div class="nav">Projects</div><div class="nav">Library</div>',
    '<div class="h">Start here</div><div class="lede">Set up your first project in three steps.</div><ol class="steps"><li class="step" id="first"><b>1</b>Import your first file<span class="btn" id="import">Import</span></li><li class="step"><b>2</b>Name your project</li><li class="step"><b>3</b>Invite a teammate</li></ol>'),
};

const temp = mkdtempSync(join(tmpdir(), 'pulse-screens-'));
const chrome = spawn(browser, ['--headless=new', '--no-first-run', '--remote-debugging-port=0', `--user-data-dir=${join(temp, 'p')}`, 'about:blank'], { stdio: 'ignore' });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
try {
  let port;
  for (let i = 0; i < 80 && !port; i++) { try { port = readFileSync(join(temp, 'p', 'DevToolsActivePort'), 'utf8').split('\n')[0]; } catch { await wait(125); } }
  const [page] = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).filter((p) => p.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((ok) => (ws.onopen = ok));
  let seq = 0; const pending = new Map();
  ws.onmessage = ({ data }) => { const m = JSON.parse(data); pending.get(m.id)?.(m.result); };
  const send = (method, params = {}) => new Promise((ok) => { const id = ++seq; pending.set(id, ok); ws.send(JSON.stringify({ id, method, params })); });
  await send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 820, deviceScaleFactor: 1, mobile: false });
  const recorded = {};
  for (const [name, html] of Object.entries(screens)) {
    await send('Page.navigate', { url: 'data:text/html;charset=utf-8,' + encodeURIComponent(html) });
    await wait(600);
    const { data } = await send('Page.captureScreenshot', { format: 'png' });
    const png = Buffer.from(data, 'base64');
    writeFileSync(join(out, name), png);
    if (name === 'start-screen-may.png') {
      const { result } = await send('Runtime.evaluate', { returnByValue: true, expression:
        `(() => { const r = (id) => { const b = document.getElementById(id).getBoundingClientRect(); return { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height) }; }; return { focus: r('first'), button: r('import') }; })()` });
      const { focus, button } = result.value;
      recorded[createHash('sha256').update(png).digest('hex')] = {
        file: name, focus, click: { x: button.x + Math.round(button.w / 2), y: button.y + Math.round(button.h / 2) },
        focusLabel: 'Import your first file',
      };
    }
  }
  writeFileSync(join(out, 'recorded-vision.json'), JSON.stringify(recorded, null, 2) + '\n');
  ws.close();
  console.log('Wrote screenshots and recorded-vision.json');
} finally { chrome.kill(); }
