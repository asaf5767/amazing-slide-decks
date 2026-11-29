// Render an assembled deck slide by slide and measure what the eye would catch.
//   node scripts/render_slides.mjs <deck.html> <png dir|-> [slide number]
// Prints JSON: {"slides":[{"i":1,"issues":[...],"hebrewFamilies":[...]}]}
// Needs Chrome/Chromium/Edge: DECK_CHROME, else the usual install paths.
import { chromium } from 'playwright-core';
import { existsSync, mkdirSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import path from 'node:path';

const CANDIDATES = [
  process.env.DECK_CHROME,
  '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
].filter(Boolean);

export function findBrowser() {
  const found = CANDIDATES.find(p => existsSync(p));
  if (!found) throw new Error('browser.missing');
  return found;
}

// Runs inside the page, on the active slide.
function measure() {
  const BANNED_FONTS = ['inter', 'roboto', 'arial', 'helvetica', 'system-ui', '-apple-system', 'segoe ui', 'blinkmacsystemfont'];
  const BANNED_TEXT = /\b(option [abc]|style [abc]|lorem ipsum|placeholder|template|preset)\b/i;
  const HEB = /[\u0590-\u05FF]/;
  const slide = document.querySelector('.slide.active');
  const issues = [];
  const families = new Set();
  const lum = (c) => { const v = c / 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const rgb = (s) => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const L = (c) => 0.2126 * lum(c.r) + 0.7152 * lum(c.g) + 0.0722 * lum(c.b);
  function background(el) {
    const box = el.getBoundingClientRect();
    const cx = (box.left + box.right) / 2, cy = (box.top + box.bottom) / 2;
    for (let n = el; n && n !== document.documentElement; n = n.parentElement) {
      const cs = getComputedStyle(n);
      const r = n.getBoundingClientRect();
      // A positioned label that sits outside an ancestor's box is not painted on its background.
      if (n !== el && (cx < r.left || cx > r.right || cy < r.top || cy > r.bottom)) continue;
      if (cs.backgroundImage && cs.backgroundImage !== 'none') return null; // gradient/image: cannot judge
      const c = rgb(cs.backgroundColor);
      if (c && c.a > 0.5) return c;
    }
    return { r: 255, g: 255, b: 255, a: 1 };
  }
  for (const bad of slide.querySelectorAll('.viz-error')) issues.push({ kind: 'viz_error', detail: bad.dataset.error || 'visual' });
  for (const missing of slide.querySelectorAll('[data-missing]')) issues.push({ kind: 'unknown_icon', detail: missing.dataset.missing });
  const textEls = [];
  for (const el of slide.querySelectorAll('*')) {
    if (el.closest('svg') && el.tagName.toLowerCase() !== 'svg') continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0) continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    const decorative = el.closest('[data-layer="bg"]');
    if (!decorative && (r.left < -2 || r.top < -2 || r.right > 1922 || r.bottom > 1082)) {
      issues.push({ kind: 'overflow', detail: `<${el.tagName.toLowerCase()}> reaches outside the slide` });
    }
    const ownText = Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
    if (!ownText) continue;
    if (!decorative && el.scrollHeight > el.clientHeight + 4 && ['hidden', 'clip'].includes(cs.overflowY)) {
      issues.push({ kind: 'overflow', detail: `text is cut off in <${el.tagName.toLowerCase()}>` });
    }
    const size = parseFloat(cs.fontSize);
    const family = cs.fontFamily.split(',')[0].trim().replace(/^["']|["']$/g, '');
    if (BANNED_FONTS.includes(family.toLowerCase())) issues.push({ kind: 'banned_font', detail: family });
    if (HEB.test(ownText)) families.add(cs.fontFamily);
    if (!decorative && size < 24) issues.push({ kind: 'min_font', detail: `${Math.round(size)}px: "${ownText.slice(0, 40)}"` });
    if (BANNED_TEXT.test(ownText)) issues.push({ kind: 'banned_text', detail: ownText.slice(0, 60) });
    const fg = rgb(cs.color), bg = background(el);
    if (!decorative && fg && bg) {
      const a = L(fg), b = L(bg), ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      const need = size >= 48 ? 3 : 4.5;
      if (ratio < need) issues.push({ kind: 'contrast', detail: `${ratio.toFixed(1)}:1 for "${ownText.slice(0, 40)}"` });
    }
    // Inline boxes (bdi, span inside a headline) are as tall as the font's ascent+descent and
    // overlap neighbours by design; collisions are judged between block-level text only.
    if (!decorative && cs.display !== 'inline') textEls.push({ el, r });
  }
  for (let a = 0; a < textEls.length; a++) for (let b = a + 1; b < textEls.length; b++) {
    const A = textEls[a], B = textEls[b];
    if (A.el.contains(B.el) || B.el.contains(A.el)) continue;
    const w = Math.min(A.r.right, B.r.right) - Math.max(A.r.left, B.r.left);
    const h = Math.min(A.r.bottom, B.r.bottom) - Math.max(A.r.top, B.r.top);
    if (w > 4 && h > 4) issues.push({ kind: 'collision', detail: `<${A.el.tagName.toLowerCase()}> overlaps <${B.el.tagName.toLowerCase()}>` });
  }
  const seen = new Set();
  return { issues: issues.filter(i => { const k = i.kind + i.detail; if (seen.has(k)) return false; seen.add(k); return true; }), hebrewFamilies: [...families] };
}

export async function render(deckPath, pngDir, only) {
  const browser = await chromium.launch({ executablePath: findBrowser(), args: ['--allow-file-access-from-files'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
    await page.goto(pathToFileURL(path.resolve(deckPath)).href + '?static=1&slide=1');
    await page.evaluate(() => document.fonts.ready);
    const count = await page.evaluate(() => window.DeckRuntime.slides);
    if (pngDir !== '-') mkdirSync(pngDir, { recursive: true });
    const slides = [];
    for (let i = 1; i <= count; i++) {
      if (only && i !== only) continue;
      await page.evaluate((n) => window.DeckRuntime.go(n - 1, 'end'), i);
      await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
      const result = await page.evaluate(measure);
      if (pngDir !== '-') await page.screenshot({ path: path.join(pngDir, String(i).padStart(2, '0') + '.png') });
      slides.push({ i, ...result });
    }
    return { slides };
  } finally {
    await browser.close();
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [deckPath, pngDir = '-', only] = process.argv.slice(2);
  render(deckPath, pngDir, only ? +only : null)
    .then(out => process.stdout.write(JSON.stringify(out)))
    .catch(err => { process.stderr.write(String(err && err.message || err)); process.exit(3); });
}
