// Measure an assembled deck for PowerPoint export.
//   node scripts/measure_pptx.mjs <deck.html> <out dir>
// For each slide: every leaf text block (box, alignment, direction, line height, styled runs),
// then a background PNG of the slide with that text made invisible (icons, shapes, charts and
// colour blocks stay in the picture). Prints {"slides": [{"i", "bg", "blocks": [...]}]}.
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import { findBrowser } from './render_slides.mjs';

function collect() {
  const slide = document.querySelector('.slide.active');
  const SKIP = 'svg, .mock-code, .mock-terminal, script, style';
  const inlineOnly = (el) => Array.from(el.children).every((c) => {
    const d = getComputedStyle(c).display;
    return d === 'inline' || c.tagName === 'BR' || c.tagName === 'svg' || c.tagName === 'BDI';
  });
  const blocks = [];
  const candidates = Array.from(slide.querySelectorAll('*')).filter((el) => {
    if (el.closest(SKIP)) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'inline' || cs.display === 'none' || cs.visibility === 'hidden') return false;
    if (!el.textContent.trim() || !inlineOnly(el)) return false;
    return true;
  });
  const rgb = (s) => { const m = s.match(/\d+(\.\d+)?/g) || [0, 0, 0]; return m.slice(0, 3).map((v) => Math.round(+v)); };
  for (const el of candidates) {
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    const runs = [];
    const walk = (node) => {
      for (const child of node.childNodes) {
        if (child.nodeType === 3) {
          const text = child.textContent.replace(/\s+/g, ' ');
          if (!text) continue;
          const pcs = getComputedStyle(child.parentElement);
          const run = { text, color: rgb(pcs.color), bold: +pcs.fontWeight >= 600, italic: pcs.fontStyle === 'italic',
            size: parseFloat(pcs.fontSize), family: pcs.fontFamily.split(',')[0].trim().replace(/^["']|["']$/g, '') };
          const last = runs[runs.length - 1];
          if (last && !last.br && last.color.join() === run.color.join() && last.bold === run.bold && last.italic === run.italic && last.size === run.size && last.family === run.family) last.text += text;
          else runs.push(run);
        } else if (child.nodeType === 1 && child.tagName === 'BR') runs.push({ br: true });
        else if (child.nodeType === 1 && child.tagName !== 'svg') walk(child);
      }
    };
    walk(el);
    if (runs.length && runs[0].text) runs[0].text = runs[0].text.replace(/^\s+/, '');
    const lastText = [...runs].reverse().find((x) => x.text !== undefined);
    if (lastText) lastText.text = lastText.text.replace(/\s+$/, '');
    blocks.push({ x: r.left, y: r.top, w: r.width, h: r.height, align: cs.textAlign, dir: cs.direction,
      lineHeight: parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.2, fontSize: parseFloat(cs.fontSize), runs });
  }
  for (const el of candidates) el.style.setProperty('-webkit-text-fill-color', 'transparent', 'important');
  return blocks;
}

const [deckPath, outDir] = process.argv.slice(2);
mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch({ executablePath: findBrowser() });
try {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  const base = pathToFileURL(path.resolve(deckPath)).href;
  await page.goto(base + '?static=1&slide=1');
  await page.evaluate(() => document.fonts.ready);
  const count = await page.evaluate(() => window.DeckRuntime.slides);
  const slides = [];
  for (let i = 1; i <= count; i++) {
    await page.goto(base + `?static=1&slide=${i}`);
    await page.evaluate(() => document.fonts.ready);
    const blocks = await page.evaluate(collect);
    const bg = path.join(outDir, `bg-${String(i).padStart(2, '0')}.png`);
    await page.screenshot({ path: bg });
    slides.push({ i, bg, blocks });
  }
  process.stdout.write(JSON.stringify({ slides }));
} catch (err) {
  process.stderr.write(String(err && err.message || err));
  process.exit(3);
} finally {
  await browser.close();
}
