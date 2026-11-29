// Print an assembled deck to PDF, one 1920x1080 page per slide, fully built, no motion.
//   node scripts/export_pdf.mjs <deck.html> <out.pdf>
import { chromium } from 'playwright-core';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import { findBrowser } from './render_slides.mjs';

const [deckPath, outPath] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: findBrowser() });
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  await page.goto(pathToFileURL(path.resolve(deckPath)).href + '?static=1&slide=1');
  await page.evaluate(() => document.fonts.ready);
  await page.emulateMedia({ media: 'print' });
  await page.pdf({ path: outPath, width: '1920px', height: '1080px', printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } });
} catch (err) {
  process.stderr.write(String(err && err.message || err));
  process.exit(3);
} finally {
  await browser.close();
}
