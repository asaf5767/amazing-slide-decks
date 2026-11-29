// Typing into a headline in the editor saves it into the slide's source file.
const test = require('node:test');
const assert = require('node:assert');
const { spawn } = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const ROOT = path.resolve(__dirname, '..', '..');

test('edit a headline in place', async () => {
  const { chromium } = await import(path.join(ROOT, 'node_modules/playwright-core/index.mjs'));
  const { findBrowser } = await import(path.join(ROOT, 'scripts/render_slides.mjs'));
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'deck-editor-'));
  const folder = path.join(data, 'projects', '0000000005e0');
  fs.cpSync(path.join(ROOT, 'examples/smoke-deck'), folder, { recursive: true });
  const proc = spawn('python3', ['-m', 'studio.start', '--no-browser', '--port', '0'], { cwd: ROOT, env: { ...process.env, DECK_STUDIO_DATA: data } });
  const url = await new Promise((r) => proc.stdout.on('data', (c) => { const m = String(c).match(/http:\/\/127\.0\.0\.1:\d+\//); if (m) r(m[0]); }));
  const browser = await chromium.launch({ executablePath: findBrowser() });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    await page.goto(url + '#/edit/0000000005e0');
    await page.waitForSelector('#ed-iframe');
    const frame = page.frameLocator('#ed-iframe');
    const headline = frame.locator('.headline').first();
    await headline.click();
    await page.keyboard.press('Control+A');
    await page.keyboard.type('כותרת חדשה לגמרי');
    await page.keyboard.press('Enter');
    await page.waitForTimeout(1200);
    assert.equal(await page.textContent('#ed-status'), 'נשמר');
    const source = fs.readFileSync(path.join(folder, 'slides', '01.html'), 'utf-8');
    assert.match(source, /כותרת חדשה לגמרי/);
    assert.match(source, /data-anim="rise"/);
    await page.screenshot({ path: path.join(os.tmpdir(), 'editor.png') });

  } finally {
    await browser.close();
    proc.kill();
  }
});
