const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const { launchBrowser, startStudio } = require('./browser-harness');

test('storm demo opens, presents, replays its saved events and edits without a worker', async (t) => {
  const data = fs.mkdtempSync(path.join(os.tmpdir(), 'storm-studio-'));
  // The only executable this test can start as a worker is a local login-error stub.
  const diagnostic = '{"type":"result","is_error":true,"result":"Not logged in \\u00b7 Please run /login"}';
  const win = process.platform === 'win32';
  const stub = path.join(data, win ? 'signed-out.cmd' : 'signed-out');
  fs.writeFileSync(stub, win ? `@echo ${diagnostic}\r\n@exit /b 1\r\n` : `#!/bin/sh\nprintf '%s\\n' '${diagnostic}'\nexit 1\n`, { mode: 0o700 });
  const old = process.env.DECK_CLAUDE;
  process.env.DECK_CLAUDE = stub;
  let url;
  try { url = await startStudio(t, data); }
  finally { if (old === undefined) delete process.env.DECK_CLAUDE; else process.env.DECK_CLAUDE = old; }
  t.after(() => fs.rmSync(data, { recursive: true, force: true }));
  const browser = await launchBrowser(t);
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on('pageerror', (err) => errors.push(err.message));
  await page.goto(url);
  await page.getByRole('button', { name: /דמו הסופה.*Open storm demo/ }).waitFor();
  await page.click('#lang-toggle');
  await page.getByRole('button', { name: /Open storm demo.*דמו הסופה/ }).click();
  await page.locator('#theater.phase-done').waitFor();
  assert.match(await page.textContent('#th-recording'), /original build, not live model generation/);
  const presentation = await Promise.all([page.waitForEvent('popup'), page.click('#th-present')]).then(([p]) => p);
  await presentation.waitForFunction(() => window.DeckRuntime?.state.slide === 0);
  assert.equal(await presentation.locator('section.slide').count(), 6);
  await presentation.close();
  for (const link of await page.locator('#th-openings a').all()) {
    const [opening] = await Promise.all([page.waitForEvent('popup'), link.click()]);
    await opening.waitForFunction(() => window.DeckRuntime?.state.slide === 0);
    assert.equal(await opening.locator('section.slide').count(), 1);
    await opening.close();
  }
  assert.equal(await page.locator('#th-openings a').count(), 3);
  await page.click('#th-replay');
  await page.locator('#theater.phase-ideas').waitFor();
  assert.match(await page.textContent('#th-status'), /Recorded build/);
  await page.locator('#theater.phase-done').waitFor({ timeout: 60000 });
  assert.ok(!(await page.locator('#th-replay').isDisabled()));
  await page.click('#th-edit');
  await page.locator('#ed-rail li').first().waitFor();
  assert.equal(await page.locator('#ed-rail li').count(), 6);
  assert.equal(await page.locator('#ed-actions [data-export]').count(), 2);
  assert.ok(!fs.existsSync(path.join(data, 'logs/jobs.json')));

  await page.goto(url + '#/new');
  await page.fill('#material', 'Local login test');
  await page.click('#go');
  await page.getByText(/Not logged in · Please run \/login/).waitFor();
  assert.match(await page.textContent('#th-stopped'), /local terminal/);
  assert.deepEqual(errors, []);
});
