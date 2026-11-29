// Drives a real browser through the motion fixture deck: words split, magic move, draw,
// path, transitions — and fails on any page error.
const test = require('node:test');
const assert = require('node:assert');
const { execFileSync } = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');

const ROOT = path.resolve(__dirname, '..', '..');

function assembleFixture() {
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'deck-motion-'));
  fs.cpSync(path.join(ROOT, 'tests/fixtures/decks/motion'), path.join(data, 'projects', '0000000a0710'), { recursive: true });
  const out = execFileSync('python3', ['-c', 'import sys; sys.path.insert(0, sys.argv[1]); from studio import assemble; print(assemble.assemble("0000000a0710"))', ROOT],
    { env: { ...process.env, DECK_STUDIO_DATA: data }, encoding: 'utf-8' }).trim();
  return out;
}

test('motion deck runs without errors and splits words', async () => {
  const { chromium } = await import(path.join(ROOT, 'node_modules/playwright-core/index.mjs'));
  const { findBrowser } = await import(path.join(ROOT, 'scripts/render_slides.mjs'));
  const deckPath = assembleFixture();
  const browser = await chromium.launch({ executablePath: findBrowser() });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
    const errors = [];
    page.on('pageerror', (e) => errors.push(String(e)));
    page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
    await page.goto('file://' + deckPath);
    await page.waitForTimeout(400);
    const words = await page.evaluate(() => Array.from(document.querySelectorAll('.slide.active .wi')).map((w) => w.textContent));
    assert.deepEqual(words.slice(0, 3), ['ה-', 'AI', 'לא']);
    assert.ok(words.includes('העבודה'), 'accent word split inside span');
    await page.keyboard.press('ArrowLeft');   // RTL: next
    await page.waitForTimeout(1200);
    await page.keyboard.press('ArrowLeft');
    await page.waitForTimeout(1500);
    const at = await page.evaluate(() => window.DeckRuntime.state.slide);
    assert.equal(at, 2);
    await page.keyboard.press('ArrowRight');  // back
    await page.waitForTimeout(1200);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
});
