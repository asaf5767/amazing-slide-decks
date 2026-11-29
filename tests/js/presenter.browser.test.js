// Presenter and audience windows stay in sync through the studio server (same origin).
const test = require('node:test');
const assert = require('node:assert');
const { spawn } = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const ROOT = path.resolve(__dirname, '..', '..');

function startStudio() {
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'deck-presenter-'));
  fs.cpSync(path.join(ROOT, 'examples/smoke-deck'), path.join(data, 'projects', '0000000005e0'), { recursive: true });
  const proc = spawn('python3', ['-m', 'studio.start', '--no-browser', '--port', '0'], { cwd: ROOT, env: { ...process.env, DECK_STUDIO_DATA: data } });
  return new Promise((resolve) => {
    proc.stdout.on('data', (chunk) => {
      const m = String(chunk).match(/http:\/\/127\.0\.0\.1:(\d+)\//);
      if (m) resolve({ proc, url: m[0] });
    });
  });
}

test('presenter drives the audience and resyncs when opened late', async () => {
  const { chromium } = await import(path.join(ROOT, 'node_modules/playwright-core/index.mjs'));
  const { findBrowser } = await import(path.join(ROOT, 'scripts/render_slides.mjs'));
  const { proc, url } = await startStudio();
  const browser = await chromium.launch({ executablePath: findBrowser() });
  try {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
    const audience = await ctx.newPage();
    await audience.goto(url + 'present/0000000005e0');
    await audience.waitForTimeout(500);
    await audience.keyboard.press('ArrowLeft');            // RTL next -> slide 2
    await audience.waitForTimeout(400);
    const presenter = await ctx.newPage();                   // opened late
    await presenter.goto(url + 'present/0000000005e0?presenter=1');
    await presenter.waitForTimeout(800);
    assert.equal(await presenter.evaluate(() => window.DeckPresenter.slide), 1);
    assert.match(await presenter.textContent('.pv-count'), /2\s*\/\s*6/);
    await presenter.click('.pv-next');
    await presenter.waitForTimeout(600);
    assert.equal(await audience.evaluate(() => window.DeckRuntime.state.slide), 2);
    assert.ok(await presenter.textContent('.pv-notes') !== null);
  } finally {
    await browser.close();
    proc.kill();
  }
});
