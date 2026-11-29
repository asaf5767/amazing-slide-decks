// The editable elements the browser offers must line up, one for one, with the source
// elements the server edits (studio/editing.py) — on every slide of the showcase.
const test = require('node:test');
const assert = require('node:assert');
const { spawn } = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const ROOT = path.resolve(__dirname, '..', '..');

function startStudio() {
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'deck-edit-'));
  fs.cpSync(path.join(ROOT, 'examples/showcase'), path.join(data, 'projects', '0000000005c0'), { recursive: true });
  const proc = spawn('python3', ['-m', 'studio.start', '--no-browser', '--port', '0'], { cwd: ROOT, env: { ...process.env, DECK_STUDIO_DATA: data } });
  return new Promise((resolve) => proc.stdout.on('data', (c) => { const m = String(c).match(/http:\/\/127\.0\.0\.1:(\d+)\//); if (m) resolve({ proc, url: m[0] }); }));
}
const norm = (s) => s.replace(/\s+/g, ' ').trim();

test('browser editable elements match the server, slide by slide', async () => {
  const { chromium } = await import(path.join(ROOT, 'node_modules/playwright-core/index.mjs'));
  const { findBrowser } = await import(path.join(ROOT, 'scripts/render_slides.mjs'));
  const { proc, url } = await startStudio();
  const browser = await chromium.launch({ executablePath: findBrowser() });
  try {
    const res = await fetch(url + 'api/slides?id=0000000005c0');
    const { slides } = await res.json();
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
    for (const s of slides) {
      await page.goto(`${url}present/0000000005c0?edit=1&slide=${s.i}`);
      const texts = await page.evaluate(() => Array.from(document.querySelectorAll('[data-editable]')).map((e) => e.textContent));
      assert.deepEqual(texts.map(norm), s.editable.map(norm), `slide ${s.i}`);
    }
  } finally {
    await browser.close();
    proc.kill();
  }
});
