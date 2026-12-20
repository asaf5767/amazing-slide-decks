/* stage-deck runtime. Reads the resolved deck from <script id="deck-data" type="application/json">
   (written by build.py) and plays it. Deck text is only ever set with textContent. */
(() => {
  'use strict';
  const DATA = JSON.parse(document.getElementById('deck-data').textContent);
  const deck = DATA.deck, images = DATA.images || {}, options = DATA.options || {};
  const DIR = deck.dir === 'ltr' ? 'ltr' : 'rtl', SIGN = DIR === 'rtl' ? 1 : -1;  // +1: "forward" moves content rightward
  const T = DIR === 'rtl'
    ? { slide: (a, b) => `שקף ${a} מתוך ${b}`, step: (a, b) => `שלב ${a} מתוך ${b}`, source: 'מקור: ', motion: 'הפחתת תנועה', replay: 'הפעלה חוזרת',
        full: 'מסך מלא', exitFull: 'יציאה מתצוגת במה', prev: 'הקודם', next: 'הבא', level: 'רמת עיצוב', controls: 'שליטה במצגת', points: 'נק׳' }
    : { slide: (a, b) => `Slide ${a} of ${b}`, step: (a, b) => `step ${a} of ${b}`, source: 'Source: ', motion: 'Reduce motion', replay: 'Replay',
        full: 'Full screen', exitFull: 'Exit stage view', prev: 'Back', next: 'Next', level: 'Look', controls: 'Deck controls', points: 'pts' };
  const SVGNS = 'http://www.w3.org/2000/svg';
  const wanted = location.hash.slice(1);
  let mode = wanted === 'quiet' || wanted === 'stage' ? wanted : (options.mode === 'quiet' || deck.mode === 'quiet' ? 'quiet' : 'stage');
  let reduceMotion = Boolean(options.static) || new URLSearchParams(location.search).get('motion') !== '1';

  // ---- tiny DOM helpers -------------------------------------------------------------
  function h(tag, attrs = {}, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === 'text') node.textContent = v; else node.setAttribute(k, v);
    }
    for (const kid of kids) if (kid != null && kid !== '') node.append(kid);
    return node;
  }
  function s(tag, attrs = {}, parent, text) {
    const node = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (text != null) node.textContent = text;
    if (parent) parent.append(node);
    return node;
  }
  // Each word becomes an inline-block (so it can move) that keeps the slide's direction, so
  // "Pulse:" keeps its colon on the reading side. Only signed numbers like "+25" are forced LTR.
  // A sentence written mostly in the other script (a Hebrew quote in an English deck) gets that
  // script's direction, or its words would line up backwards, but stays aligned with the deck.
  // An optional emphasis phrase (an exact substring) is wrapped in .mark.
  function words(el, text, emphasis) {
    const hebrew = (String(text).match(/[֐-׿]/g) || []).length, latin = (String(text).match(/[A-Za-z]/g) || []).length;
    const own = hebrew > latin ? 'rtl' : latin > hebrew ? 'ltr' : DIR;
    if (own !== DIR) { el.dir = own; el.style.textAlign = DIR === 'rtl' ? 'right' : 'left'; }
    // Each animated word is an inline block, so bidi cannot infer the direction of a
    // run of words. Isolate the phrase, not the individual words, in mixed headlines.
    const foreign = own === 'rtl' ? /[A-Za-z]/ : /[֐-׿]/;
    const local = own === 'rtl' ? /[֐-׿]/ : /[A-Za-z]/;
    const opposite = (part) => foreign.test(part) && !local.test(part);
    const word = (text) => h('span', { class: 'w', dir: /^[+\-−×]?[\d.,]+%?$/.test(text) ? 'ltr' : null, text });
    const add = (target, chunk) => {
      const parts = String(chunk).split(/(\s+)/);
      for (let i = 0; i < parts.length; i++) {
        const part = parts[i];
        if (!part || /^\s+$/.test(part)) { target.append(part); continue; }
        let end = i;
        while (opposite(parts[end]) && !/[:;,.!?]$/.test(parts[end]) && end + 2 < parts.length && opposite(parts[end + 2])) end += 2;
        if (end === i) { target.append(word(part)); continue; }
        const run = h('bdi', { dir: own === 'rtl' ? 'ltr' : 'rtl', class: 'phrase' });
        const suffix = parts[end].match(/[:;,.!?]+$/)?.[0] || '';
        parts[end] = parts[end].slice(0, parts[end].length - suffix.length);
        for (; i < end; i += 2) run.append(word(parts[i]), parts[i + 1]);
        run.append(word(parts[end]));
        target.append(run);
        if (suffix) target.append(suffix);
      }
    };
    const at = emphasis ? String(text).indexOf(emphasis) : -1;
    if (at < 0) { add(el, text); return el; }
    add(el, text.slice(0, at));
    const mark = h('span', { class: 'mark' });
    add(mark, emphasis);
    el.append(mark);
    add(el, text.slice(at + emphasis.length));
    return el;
  }
  const fmt = (v, d = 1) => `${Math.round(v * 10 ** d) / 10 ** d}`;
  const signed = (v) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${fmt(Math.abs(v))}`;
  const pathOf = (pts) => 'M' + pts.map((p) => `${p.x},${p.y}`).join('L');
  const textDir = { direction: DIR };

  // ---- motion: every animation is tracked; stopping snaps to the CSS end state ---------
  const running = new Set();
  const OUT = 'cubic-bezier(.22,1,.36,1)', IN_OUT = 'cubic-bezier(.65,0,.35,1)', POP = 'cubic-bezier(.34,1.56,.64,1)';
  const easeInOut = (t) => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  const easeOut = (t) => 1 - Math.pow(1 - t, 3);
  function play(target, keyframes, opts) {
    const a = target.animate(keyframes, { fill: 'backwards', easing: OUT, ...opts });
    running.add(a);
    a.finished.then(() => { if (a.effect.getTiming().fill !== 'forwards') running.delete(a); }, () => running.delete(a));
    return a;
  }
  const from = (target, props, opts) => play(target, [{ ...props, offset: 0 }], opts);
  const fade = (list, opts) => list.forEach((n) => n && from(n, { opacity: 0 }, { duration: 300, ...opts }));
  const rise = (el, t0, gap = 70) => el.querySelectorAll('.w').forEach((w, n) => from(w, { transform: 'translateY(55%)', opacity: 0 }, { duration: 640, delay: t0 + n * gap }));
  function tween(duration, update, { delay = 0, ease = easeInOut, done } = {}) {
    let id = 0, over = false;
    const start = performance.now() + delay;
    const handle = { endTime: delay + duration, cancel() { if (over) return; over = true; cancelAnimationFrame(id); running.delete(handle); if (done) done(); } };
    const frame = (now) => {
      const t = Math.min(1, Math.max(0, (now - start) / duration));
      update(ease(t));
      if (t < 1) id = requestAnimationFrame(frame); else handle.cancel();
    };
    update(0);
    id = requestAnimationFrame(frame);
    running.add(handle);
    return handle;
  }
  let cleanups = [];
  function stopAll() {
    for (const a of [...running]) a.cancel();
    running.clear();
    cleanups.forEach((fn) => fn());
    cleanups = [];
  }

  // ---- shared slide chrome ------------------------------------------------------------
  function frame(slide, i, kind) {
    const el = h('section', { class: `slide ${kind}`, 'data-step': '0', 'aria-roledescription': DIR === 'rtl' ? 'שקף' : 'slide', 'aria-label': T.slide(i + 1, deck.total || deck.slides.length) });
    const sources = h('span', { class: 'sources' });
    if (slide.sources && slide.sources.length) {
      sources.append(T.source);
      slide.sources.forEach((f, n) => { if (n) sources.append(', '); sources.append(h('bdi', { dir: 'ltr', text: f })); });
    }
    const end = h('span', { class: 'end' });
    if (deck.logo && images[deck.logo.image] && kind !== 'k-title') end.append(logoMark('small'));
    end.append(h('span', { dir: 'ltr', text: `${slide.number || i + 1} / ${deck.total || deck.slides.length}` }));
    el.append(h('footer', { class: 'foot' }, sources, end));
    return el;
  }
  // The person's logo: big on the title, small in every footer. On a background where it would
  // disappear (dark marks on Stage, light marks on Quiet), it sits on a plate.
  function logoMark(size) {
    const [w, hh] = deck.logo.imageSize;
    const box = h('span', { class: `logo ${size}` }, h('img', { src: images[deck.logo.image], alt: '' }));
    box.style.aspectRatio = `${w} / ${hh}`;
    return box;
  }
  const one = (stage, quiet = () => {}) => ({ steps: 1, stage: [stage], quiet: [quiet] });

  // Shrink text until it fits its box in at most `lines` lines (layout px, so the stage scale
  // does not matter). Called once fonts are loaded and again when the look changes.
  function fitText(el, lines) {
    if (!el) return;
    el.style.fontSize = '';
    const base = parseFloat(getComputedStyle(el).fontSize);
    let size = base;
    for (let n = 0; n < 24; n++) {
      const lh = parseFloat(getComputedStyle(el).lineHeight) || size * 1.1;
      const wide = el.scrollWidth > el.clientWidth + 1, tall = el.offsetHeight > lines * lh + 2;
      if ((!wide && !tall) || size < base * .55) break;
      size *= .95;
      el.style.fontSize = `${size}px`;
    }
  }

  // ---- slide kinds --------------------------------------------------------------------
  function titleSlide(slide, i) {
    const el = frame(slide, i, 'k-title');
    const head = words(h('h1', { class: 'headline' }), slide.headline);
    const rule = h('div', { class: 'rule', 'aria-hidden': 'true' });
    const sub = h('p', { class: 'sub', text: slide.sub || '' });
    const arcs = s('svg', { class: 'arcs', viewBox: '0 0 1000 1000', 'aria-hidden': 'true' });
    [[500, 3], [400, 2], [300, 1.5], [200, 1]].forEach(([r, w]) => s('circle', { cx: 500, cy: 500, r, 'stroke-width': w * 2, pathLength: 1 }, arcs));
    const mark = deck.logo && images[deck.logo.image] ? logoMark('big') : null;
    el.append(arcs, h('div', { class: 'stack' }, mark, head, rule, sub));
    rule.style.transformOrigin = DIR === 'rtl' ? 'right' : 'left';
    return { el, fit: () => fitText(head, 2), ...one((t0) => {
      arcs.querySelectorAll('circle').forEach((c, n) => from(c, { strokeDashoffset: 1 }, { duration: 1800, delay: t0 + n * 140, easing: 'cubic-bezier(.45,0,.2,1)' }));
      if (mark) from(mark, { opacity: 0, transform: 'translateY(-14px)' }, { duration: 600, delay: t0 });
      rise(head, t0);
      from(rule, { transform: 'scaleX(0)' }, { duration: 700, delay: t0 + 350, easing: IN_OUT });
      from(sub, { opacity: 0, transform: 'translateY(16px)' }, { duration: 600, delay: t0 + 550 });
    }) };
  }

  function statementSlide(slide, i) {
    const el = frame(slide, i, 'k-statement');
    const head = words(h('h1', { class: 'headline' }), slide.headline, slide.emphasis);
    const sub = slide.sub ? h('p', { class: 'sub', text: slide.sub }) : null;
    el.append(h('div', { class: 'stack' }, head, sub));
    const mark = head.querySelector('.mark');
    return { el, fit: () => fitText(head, 3), ...one((t0) => {
      rise(head, t0, 85);
      const n = head.querySelectorAll('.w').length;
      if (mark) from(mark, { backgroundSize: '0% .12em' }, { duration: 750, delay: t0 + n * 85 + 250, easing: IN_OUT });
      if (sub) from(sub, { opacity: 0, transform: 'translateY(16px)' }, { duration: 600, delay: t0 + n * 85 + 400 });
    }) };
  }

  function numberSlide(slide, i) {
    const el = frame(slide, i, 'k-number');
    const d = slide.display;
    const num = h('span', { dir: 'ltr', text: `${d.prefix}${fmt(d.to, d.decimals)}${d.suffix}` });
    const figure = h('p', { class: 'figure' }, num, d.unit ? h('small', { text: d.unit }) : null);
    const tick = h('div', { class: 'tick', 'aria-hidden': 'true' });
    const label = words(h('h1', { class: 'label' }), slide.label);
    const context = slide.context ? h('p', { class: 'context', text: slide.context }) : null;
    el.append(h('div', { class: 'stack' }, figure, tick, label, context));
    tick.style.transformOrigin = DIR === 'rtl' ? 'right' : 'left';
    return { el, fit: () => fitText(label, 2), ...one((t0) => {
      const final = num.textContent;
      from(figure, { opacity: 0, transform: 'translateY(40px) scale(.96)' }, { duration: 700, delay: t0 });
      tween(1400, (p) => { num.textContent = `${d.prefix}${fmt(d.from + (d.to - d.from) * p, d.decimals)}${d.suffix}`; },
        { delay: t0 + 100, ease: easeOut, done: () => { num.textContent = final; } });
      from(tick, { transform: 'scaleX(0)' }, { duration: 600, delay: t0 + 900, easing: IN_OUT });
      rise(label, t0 + 1100, 60);
      if (context) from(context, { opacity: 0, transform: 'translateY(16px)' }, { duration: 600, delay: t0 + 1600 });
    }) };
  }

  function trendSlide(slide, i) {
    const el = frame(slide, i, 'k-trend');
    const head = words(h('h1', { class: 'headline' }), slide.headline);
    const title = h('p', { class: 'chart-title', text: slide.chartTitle || '' });
    const unit = slide.unit || '';
    const values = slide.series.map((p) => p.value);
    const low = Math.min(0, ...values) * 1.12, high = Math.max(0, ...values) * 1.12;
    const span = high - low || 1;
    const stepSize = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000].find((n) => span / n <= 5) || Math.ceil(span / 5);
    const bottom = Math.floor(low / stepSize) * stepSize;
    const top = Math.ceil(high / stepSize) * stepSize || (bottom === 0 ? stepSize : 0);
    const yOf = (v) => 560 - (v - bottom) * 520 / (top - bottom);
    const gap = 1220 / Math.max(1, slide.series.length - 1);
    const pts = slide.series.map((p, n) => ({ ...p, x: 120 + gap * n, y: yOf(p.value) }));
    const first = pts[0], last = pts[pts.length - 1];
    const hasGain = last.value !== first.value;
    const [ja, jb] = slide.jump || [];
    const hasJump = Number.isInteger(ja) && Boolean(pts[jb]);
    el.classList.toggle('no-gain', !hasGain);
    const plot = s('svg', { class: 'plot', viewBox: '0 0 1680 670', role: 'img', 'aria-label': `${slide.chartTitle}: ${pts.map((p) => `${p.label} ${fmt(p.value)}${unit}`).join(', ')}` });
    el.append(head, title, plot);

    for (let v = bottom; v <= top; v += stepSize) {
      s('line', { class: 'grid', x1: 100, x2: 1360, y1: yOf(v), y2: yOf(v) }, plot);
      s('text', { class: 'tick-label', x: 84, y: yOf(v) + 9, 'text-anchor': 'end' }, plot, `${fmt(v)}${unit}`);
    }
    for (const p of pts) s('text', { class: 'month', x: p.x, y: 610, 'text-anchor': 'middle', ...textDir }, plot, p.label);

    let area, baseline, bracket, gainNum, gainUnit, gainSpan;
    if (hasGain) {
      const areaPts = pts.map((p) => `${p.x},${p.y}`).concat([`${last.x},${first.y}`, `${first.x},${first.y}`]).join(' ');
      area = s('polygon', { class: 'area gain keep', points: areaPts }, plot);
      area.style.transformOrigin = `0 ${first.y}px`;
      baseline = s('path', { class: 'baseline gain keep', d: `M${first.x},${first.y}H1430`, pathLength: 1 }, plot);
      bracket = s('g', { class: 'bracket gain' }, plot);
      bracket.style.transformOrigin = `1430px ${first.y}px`;
      s('line', { x1: 1430, x2: 1430, y1: first.y, y2: last.y }, bracket);
      s('line', { x1: 1416, x2: 1444, y1: first.y, y2: first.y }, bracket);
      s('line', { x1: 1416, x2: 1444, y1: last.y, y2: last.y }, bracket);
      const mid = (first.y + last.y) / 2;
      const anchor = DIR === 'rtl' ? 'end' : 'start';
      gainNum = s('text', { class: 'gain-num gain', x: 1470, y: mid + 20, direction: 'ltr' }, plot, signed(last.value - first.value));
      gainUnit = s('text', { class: 'gain-unit gain', x: 1470, y: mid + 110, 'text-anchor': anchor, ...textDir }, plot, slide.gainUnit || '');
      gainSpan = s('text', { class: 'gain-span gain', x: 1470, y: mid + 152, 'text-anchor': anchor, ...textDir }, plot, slide.gainSpan || '');
    }
    let event, flag, jumpPath, focusVals = [], jumpNum, jumpUnit;
    const a = hasJump ? pts[ja] : null, b = hasJump ? pts[jb] : null;
    if (hasJump) {
      event = s('line', { class: 'event focus', x1: b.x, x2: b.x, y1: 74, y2: 560 }, plot);
      event.style.transformOrigin = `${b.x}px 74px`;
      // The question sits on the line's left: right-aligned there in Hebrew, ending there in English.
      flag = s('text', { class: 'flag focus', x: b.x - 14, y: 58, 'text-anchor': DIR === 'rtl' ? 'start' : 'end', ...textDir }, plot, slide.question || '');
    }
    const trace = s('path', { class: 'trace', d: pathOf(pts), pathLength: 1 }, plot);
    if (hasJump) jumpPath = s('path', { class: 'jump focus', d: pathOf([a, b]), pathLength: 1 }, plot);
    const dots = pts.map((p, n) => s('circle', { class: hasJump && (n === ja || n === jb) ? 'dot key' : 'dot', cx: p.x, cy: p.y, r: 10 }, plot));
    // Put labels above points near the bottom, clear of the category labels below the axis.
    const labelY = (p, gap) => p.y > 505 ? p.y - 30 : p.y + gap;
    const ends = [
      s('text', { class: 'val ends', x: first.x, y: labelY(first, 56), 'text-anchor': 'middle' }, plot, `${fmt(first.value)}${unit}`),
      s('text', { class: 'val ends', x: last.x, y: last.y < 90 ? last.y + 56 : last.y - 30, 'text-anchor': 'middle' }, plot, `${fmt(last.value)}${unit}`),
    ];
    if (hasJump) {
      focusVals = [
        s('text', { class: 'val focus', x: a.x + 18, y: labelY(a, 50) }, plot, `${fmt(a.value)}${unit}`),
        s('text', { class: 'val focus', x: b.x + 18, y: labelY(b, 42) }, plot, `${fmt(b.value)}${unit}`),
      ];
      const jx = Math.max(360, a.x + .22 * (b.x - a.x));
      const jy = Math.max(145, Math.min(475, b.y));
      jumpNum = s('text', { class: 'jump-num focus', x: jx, y: jy - 6, 'text-anchor': 'end', direction: 'ltr' }, plot, signed(b.value - a.value));
      jumpUnit = s('text', { class: 'jump-unit focus', x: jx, y: jy + 50, 'text-anchor': DIR === 'rtl' ? 'start' : 'end', ...textDir }, plot, slide.jumpUnit || '');
    }
    const tip = s('g', { class: 'tip', 'aria-hidden': 'true' }, plot);
    const tipText = s('text', { y: -30, 'text-anchor': 'middle' }, tip);

    // Hover and keyboard readout: every value is also in the labels and the source file.
    const crosshair = s('line', { class: 'crosshair', visibility: 'hidden', 'aria-hidden': 'true' }, plot);
    const readout = h('output', { class: 'readout', hidden: '' });
    el.append(readout);
    const inspect = (p) => {
      for (const k of ['x1', 'x2']) crosshair.setAttribute(k, p.x);
      crosshair.setAttribute('y1', p.y + 14); crosshair.setAttribute('y2', 560);
      crosshair.setAttribute('visibility', 'visible');
      readout.textContent = `${p.label}: ${fmt(p.value)}${unit}`;
      readout.style.left = `${120 + Math.min(p.x + 20, 1240)}px`;
      readout.style.top = `${300 + p.y + 24}px`;
      readout.hidden = false;
    };
    const clear = () => { readout.hidden = true; crosshair.setAttribute('visibility', 'hidden'); };
    pts.forEach((p) => {
      const hit = s('circle', { class: 'hit', tabindex: 0, cx: p.x, cy: p.y, r: 26, role: 'img', 'aria-label': `${p.label}: ${fmt(p.value)}${unit}` }, plot);
      hit.addEventListener('focus', () => inspect(p));
      hit.addEventListener('blur', clear);
    });
    plot.addEventListener('pointermove', (e) => {
      if (e.pointerType === 'touch') return;
      const r = plot.getBoundingClientRect(), x = (e.clientX - r.left) * 1680 / r.width;
      if (x < 100 || x > 1360) return clear();
      inspect(pts[Math.max(0, Math.min(pts.length - 1, Math.round((x - 120) / gap)))]);
    });
    plot.addEventListener('pointerleave', clear);

    const valueAt = (x) => {
      const n = Math.max(0, Math.min(pts.length - 2, Math.floor((x - 120) / gap)));
      const p = pts[n], q = pts[n + 1] || p;
      return p.value + (q.value - p.value) * Math.max(0, Math.min(1, (x - p.x) / ((q.x - p.x) || 1)));
    };
    const gainParts = [area, baseline, bracket, gainNum, gainUnit, gainSpan].filter(Boolean);
    const focusParts = [event, flag, jumpPath, ...focusVals, jumpNum, jumpUnit].filter(Boolean);
    const dimmed = () => [trace, ...dots.filter((d) => !d.classList.contains('key')), area, baseline].filter(Boolean);
    const leaving = () => [bracket, gainNum, gainUnit, gainSpan, ...ends].filter(Boolean);

    const stage = [(t0) => {
      rise(head, t0);
      fade([title, ...plot.querySelectorAll('.tick-label, .grid, .month')], { duration: 500, delay: t0 + 250 });
      const total = trace.getTotalLength();
      let shownFirst = false;
      dots.forEach((d) => { d.style.opacity = '0'; });
      ends.forEach((e) => { e.style.opacity = '0'; });
      tween(1700, (p) => {
        trace.style.strokeDashoffset = String(1 - p);
        const pt = trace.getPointAtLength(p * total);
        tip.style.opacity = p > 0 && p < 1 ? '1' : '0';
        tip.setAttribute('transform', `translate(${pt.x},${pt.y})`);
        tipText.textContent = `${Math.round(valueAt(pt.x))}${unit}`;
        dots.forEach((d, n) => {
          if (d.style.opacity === '0' && pts[n].x <= pt.x + .5) { d.style.opacity = ''; from(d, { transform: 'scale(0)' }, { duration: 420, easing: POP }); }
        });
        if (!shownFirst && p > .02) { shownFirst = true; ends[0].style.opacity = ''; from(ends[0], { opacity: 0 }, { duration: 300 }); }
        if (p >= 1) ends[1].style.opacity = '';
      }, { delay: t0 + 550, done() {
        trace.style.strokeDashoffset = ''; tip.style.opacity = '';
        dots.forEach((d) => { d.style.opacity = ''; }); ends.forEach((e) => { e.style.opacity = ''; });
      } });
    }];
    const quiet = [() => {}];
    if (hasGain) {
      stage.push(() => {
        from(baseline, { strokeDashoffset: 1 }, { duration: 650, easing: IN_OUT });
        from(area, { transform: 'scaleY(0)', opacity: 0 }, { duration: 800, delay: 250 });
        from(bracket, { transform: 'scaleY(0)' }, { duration: 750, delay: 350 });
        const delta = last.value - first.value, final = gainNum.textContent;
        tween(750, (p) => { gainNum.textContent = signed(delta * p); }, { delay: 350, ease: easeOut, done: () => { gainNum.textContent = final; } });
        from(gainNum, { opacity: 0 }, { duration: 200, delay: 350 });
        fade([gainUnit, gainSpan], { duration: 400, delay: 900 });
      });
      quiet.push(() => fade(gainParts));
    }
    if (hasJump) {
      stage.push(() => {
        dimmed().forEach((n) => from(n, { opacity: 1 }, { duration: 450 }));
        leaving().forEach((n) => from(n, { opacity: 1 }, { duration: 250 }));
        from(jumpPath, { strokeDashoffset: 1 }, { duration: 650, delay: 250, easing: IN_OUT });
        from(event, { transform: 'scaleY(0)' }, { duration: 550, delay: 500 });
        fade([flag], { duration: 400, delay: 800 });
        fade(focusVals, { duration: 350, delay: 650 });
        from(jumpNum, { opacity: 0, transform: 'translateY(24px)' }, { duration: 500, delay: 800 });
        fade([jumpUnit], { duration: 400, delay: 950 });
        play(dots[jb], [{ transform: 'scale(1)' }, { transform: 'scale(1.7)' }, { transform: 'scale(1)' }], { duration: 650, delay: 1150, easing: IN_OUT });
      });
      quiet.push(() => {
        fade(focusParts);
        dimmed().forEach((n) => from(n, { opacity: 1 }, { duration: 300 }));
        leaving().forEach((n) => from(n, { opacity: 1 }, { duration: 200 }));
      });
    }
    return {
      el, steps: stage.length, stage, quiet, clear, fit: () => fitText(head, 1),
      // The point the next slide opens from, once the spotlight is on screen.
      handoff: (step) => hasJump && step === stage.length - 1 ? { x: 120 + b.x, y: 300 + b.y, dot: dots[jb] } : null,
    };
  }

  function barsSlide(slide, i) {
    const el = frame(slide, i, 'k-bars');
    const head = words(h('h1', { class: 'headline' }), slide.headline);
    const title = h('p', { class: 'chart-title', text: slide.chartTitle || '' });
    const max = Math.max(...slide.items.map((x) => Math.abs(x.value))) || 1;
    const rows = h('div', { class: 'rows', role: 'img', 'aria-label': `${slide.chartTitle}: ${slide.items.map((x) => `${x.label} ${fmt(x.value)}${slide.unit || ''}`).join(', ')}` });
    const gapPx = slide.items.length > 6 ? 14 : 22;
    rows.style.gap = `${gapPx}px`;
    const parts = slide.items.map((item) => {
      // The value is isolated as LTR inside the label; the label itself keeps the slide's
      // direction so "inline-start" still means the bar's root side.
      const val = h('bdi', { dir: 'ltr', text: `${fmt(item.value)}${slide.unit || ''}` });
      const fill = h('div', { class: 'fill' }), num = h('span', { class: 'num' }, val);
      const share = Math.abs(item.value) / max;
      fill.style.width = `calc(${share} * (100% - 190px))`;
      num.style.setProperty('--at', `calc(${share} * (100% - 190px) + 22px)`);
      const row = h('div', { class: `row${item.label === slide.highlight ? ' hi' : ''}` },
        h('span', { class: 'label', dir: 'auto', text: item.label }), h('div', { class: 'track' }, fill, num));
      rows.append(row);
      return { row, fill, num, val, item };
    });
    el.append(head, title, rows);
    return { el, fit: () => fitText(head, 1), ...one((t0) => {
      rise(head, t0);
      from(title, { opacity: 0 }, { duration: 400, delay: t0 + 250 });
      parts.forEach((p, n) => {
        const at = t0 + 450 + n * 110;
        from(p.row.querySelector('.label'), { opacity: 0 }, { duration: 300, delay: at });
        from(p.fill, { transform: 'scaleX(0)' }, { duration: 900, delay: at, easing: OUT });
        from(p.num, { opacity: 0, transform: `translate(${40 * SIGN}px, -50%)` }, { duration: 900, delay: at, easing: OUT });
        const final = p.val.textContent;
        tween(900, (q) => { p.val.textContent = `${fmt(p.item.value * q)}${slide.unit || ''}`; }, { delay: at, ease: easeOut, done: () => { p.val.textContent = final; } });
      });
      const hi = parts.find((p) => p.row.classList.contains('hi'));
      if (hi) play(hi.fill, [{ filter: 'brightness(1)' }, { filter: 'brightness(1.35)' }, { filter: 'brightness(1)' }], { duration: 700, delay: t0 + 450 + parts.length * 110 + 700, easing: IN_OUT });
    }) };
  }

  function imageFrame(name, size, box) {
    const [w, hgt] = size;
    const scale = Math.min(box[0] / w, box[1] / hgt);
    const el = h('div', { class: 'frame' });
    el.style.width = `${w * scale}px`; el.style.height = `${hgt * scale}px`;
    el.append(h('img', { src: images[name], alt: '' }));
    return { el, scale, width: w * scale, height: hgt * scale };
  }
  function ringOn(frameEl, focus, scale) {
    const pad = 10, ring = s('svg', { class: 'ring', 'aria-hidden': 'true' });
    Object.assign(ring.style, { left: `${focus.x * scale - pad}px`, top: `${focus.y * scale - pad}px`, width: `${focus.w * scale + 2 * pad}px`, height: `${focus.h * scale + 2 * pad}px` });
    s('rect', { x: 3, y: 3, width: focus.w * scale + 2 * pad - 6, height: focus.h * scale + 2 * pad - 6, rx: 16, pathLength: 1 }, ring);
    frameEl.append(ring);
    return ring;
  }

  function compareSlide(slide, i) {
    const el = frame(slide, i, 'k-compare');
    const head = words(h('h1', { class: 'headline' }), slide.headline);
    const pair = h('div', { class: 'pair' });
    const panels = slide.panels.map((p, n) => {
      const panel = h('figure', { class: `panel ${n ? 'after' : 'before'}` }, h('p', { class: 'label', text: p.label }));
      let ring = null;
      if (p.image) {
        const f = imageFrame(p.image, p.imageSize, [800, 500]);
        panel.append(f.el);
        if (p.focus) ring = ringOn(f.el, p.focus, f.scale);
      }
      if (p.caption) panel.append(h('figcaption', { class: 'caption', text: p.caption }));
      pair.append(panel);
      return { panel, ring };
    });
    el.append(head, pair);
    const [before, after] = panels;
    return {
      el, steps: 2, fit: () => fitText(head, 1),
      stage: [(t0) => {
        rise(head, t0);
        from(before.panel, { opacity: 0, transform: `translateX(${60 * SIGN}px)` }, { duration: 700, delay: t0 + 400 });
        if (before.ring) from(before.ring.firstChild, { strokeDashoffset: 1 }, { duration: 550, delay: t0 + 1100, easing: IN_OUT });
      }, () => {
        play(after.panel, [{ opacity: 0, clipPath: DIR === 'rtl' ? 'inset(0 0 0 100%)' : 'inset(0 100% 0 0)' }, { opacity: 1, clipPath: 'inset(0 0 0 0)' }], { duration: 900, easing: IN_OUT });
        if (after.ring) from(after.ring.firstChild, { strokeDashoffset: 1 }, { duration: 550, delay: 900, easing: IN_OUT });
      }],
      quiet: [() => {}, () => fade([after.panel])],
    };
  }

  function evidenceSlide(slide, i) {
    const el = frame(slide, i, 'k-evidence');
    const fig = h('figure', { class: 'shot' });
    let ring, cursor;
    if (slide.image && images[slide.image] && slide.imageSize) {
      // A tall phone screenshot gets more height; it is narrow anyway.
      const tall = slide.imageSize[1] > slide.imageSize[0] * 1.2;
      const f = imageFrame(slide.image, slide.imageSize, tall ? [1000, 770] : [1000, 650]);
      if (tall) fig.classList.add('tall');
      fig.style.width = `${f.width}px`;
      fig.append(f.el);
      if (slide.focus && slide.highlight !== false) ring = ringOn(f.el, slide.focus, f.scale);
      if (slide.click && slide.focus && slide.highlight !== false) {
        cursor = s('svg', { class: 'cursor', viewBox: '0 0 40 48', 'aria-hidden': 'true' });
        s('path', { d: 'M3 2v38l10-9 7 15 7-3-7-15h14z', fill: '#fff', stroke: '#15112b', 'stroke-width': 2.5, 'stroke-linejoin': 'round' }, cursor);
        cursor.style.left = `${slide.click.x * f.scale}px`;
        cursor.style.top = `${slide.click.y * f.scale}px`;
        fig.append(cursor);
      }
    }
    fig.append(h('figcaption', { text: slide.caption || '' }));
    const head = h('h2', { class: slide.headline.length > 24 ? 'long' : null, text: slide.headline });
    const body = h('p', { class: 'body', text: slide.body || '' });
    const caveat = slide.caveat ? h('p', { class: 'caveat', text: slide.caveat }) : null;
    const story = h('div', { class: 'story' }, head, body, caveat);
    let sJump;
    if (slide.spark) {
      const sp = slide.spark, values = sp.series.map((p) => p.value);
      const low = Math.min(0, ...values), span = Math.max(0, ...values) - low || 1;
      const pts = sp.series.map((p, n) => ({ ...p, x: 30 + (520 / Math.max(1, sp.series.length - 1)) * n, y: 130 - (p.value - low) * 110 / span }));
      const svg = s('svg', { class: 'spark', viewBox: '0 0 580 200', 'aria-hidden': 'true' });
      s('path', { class: 's-line', d: pathOf(pts) }, svg);
      const [ja, jb] = sp.jump;
      sJump = s('path', { class: 's-jump', d: pathOf([pts[ja], pts[jb]]), pathLength: 1 }, svg);
      for (const n of [ja, jb]) s('circle', { class: 's-dot', cx: pts[n].x, cy: pts[n].y, r: 7 }, svg);
      s('text', { class: 's-val', x: pts[ja].x, y: pts[ja].y + 36, 'text-anchor': 'middle' }, svg, `${fmt(pts[ja].value)}${sp.unit || ''}`);
      s('text', { class: 's-val', x: pts[jb].x, y: pts[jb].y - 16, 'text-anchor': 'middle' }, svg, `${fmt(pts[jb].value)}${sp.unit || ''}`);
      for (const n of [ja, jb]) s('text', { class: 's-month', x: pts[n].x, y: 198, 'text-anchor': 'middle', ...textDir }, svg, pts[n].label);
      story.append(h('div', { class: 'chip' }, h('p', { text: slide.sparkTitle || '' }), svg));
    }
    el.append(fig, story);
    const chip = story.querySelector('.chip');
    return {
      el, steps: 1, takesHandoff: true, fit: () => fitText(head, 3),
      stage: [(t0) => {
        from(body, { opacity: 0, transform: 'translateY(18px)' }, { duration: 500, delay: t0 + 50 });
        if (caveat) from(caveat, { opacity: 0, transform: 'translateY(18px)' }, { duration: 500, delay: t0 + 150 });
        if (chip) from(chip, { opacity: 0 }, { duration: 450, delay: t0 + 300 });
        if (sJump) from(sJump, { strokeDashoffset: 1 }, { duration: 550, delay: t0 + 500, easing: IN_OUT });
        let ringAt = t0 + 400;
        if (cursor) {
          play(cursor, [
            { opacity: 0, transform: 'translate(260px, 230px)', easing: 'cubic-bezier(.3,.7,.2,1)' },
            { opacity: 1, transform: 'translate(200px, 180px)', offset: .12, easing: 'cubic-bezier(.3,.7,.2,1)' },
            { opacity: 1, transform: 'translate(0, 0) scale(1)', offset: .58 },
            { opacity: 1, transform: 'scale(.82)', offset: .66 },
            { opacity: 1, transform: 'scale(1)', offset: .76 },
            { opacity: 0, transform: 'scale(1)' },
          ], { duration: 1600, delay: t0 + 150, easing: 'linear', fill: 'none' });
          ringAt = t0 + 1200;
        }
        if (ring) from(ring.firstChild, { strokeDashoffset: 1 }, { duration: 550, delay: ringAt, easing: IN_OUT });
      }],
      quiet: [() => {}],
    };
  }

  function listSlide(slide, i) {
    const el = frame(slide, i, 'k-list');
    const head = words(h('h1', { class: 'headline' }), slide.headline);
    const list = h('ol', { class: (slide.items || []).length > 4 ? 'items many' : 'items' });
    (slide.items || []).forEach((item) => list.append(h('li', { text: item })));
    el.append(head, list);
    return { el, fit: () => { fitText(head, 1); list.querySelectorAll('li').forEach((li) => fitText(li, 2)); }, ...one((t0) => {
      rise(head, t0, 60);
      list.querySelectorAll('li').forEach((li, n) => from(li, { opacity: 0, transform: `translateX(${60 * SIGN}px)` }, { duration: 600, delay: t0 + 450 + n * 160 }));
    }) };
  }

  function photoSlide(slide, i) {
    const el = frame(slide, i, 'k-photo');
    const [w, hh] = slide.imageSize;
    const f = slide.focus;
    const cx = f ? (f.x + f.w / 2) / w * 100 : 50, cy = f ? (f.y + f.h / 2) / hh * 100 : 40;
    // A portrait photo would lose most of itself cropped to 16:9: it takes the far half of the
    // slide instead, and the words sit beside it.
    const portrait = hh > w * 1.05;
    if (portrait) el.classList.add('portrait');
    const img = h('img', { src: images[slide.image], alt: '' });
    img.style.objectPosition = `${cx}% ${cy}%`;
    img.style.transformOrigin = `${cx}% ${cy}%`;
    const wrap = h('div', { class: 'photo' }, img);
    const head = words(h('h1', { class: 'headline' }), slide.headline);
    const sub = slide.sub ? h('p', { class: 'sub', text: slide.sub }) : null;
    el.prepend(wrap, h('div', { class: 'scrim', 'aria-hidden': 'true' }));
    el.append(h('div', { class: 'text' }, head, sub));
    return { el, fit: () => fitText(head, portrait ? 4 : 2), ...one((t0) => {
      // A slow push toward the picture's focal point, then the words land on it.
      from(img, { transform: 'scale(1.14)' }, { duration: 2600, delay: t0, easing: 'cubic-bezier(.16,1,.3,1)' });
      from(wrap, { opacity: 0 }, { duration: 500, delay: t0 });
      rise(head, t0 + 450);
      if (sub) from(sub, { opacity: 0, transform: 'translateY(16px)' }, { duration: 600, delay: t0 + 950 });
    }) };
  }

  function gallerySlide(slide, i) {
    const n = slide.images.length;
    const el = frame(slide, i, `k-gallery n${n}`);
    const head = words(h('h1', { class: 'headline' }), slide.headline);
    const row = h('div', { class: 'gallery' });
    const figs = slide.images.map((p) => {
      const [w, hh] = p.imageSize;
      const f = p.focus;
      const img = h('img', { src: images[p.image], alt: p.caption || '' });
      img.style.objectPosition = `${f ? (f.x + f.w / 2) / w * 100 : 50}% ${f ? (f.y + f.h / 2) / hh * 100 : 40}%`;
      const fig = h('figure', {}, h('div', { class: 'pic' }, img), p.caption ? h('figcaption', { text: p.caption }) : null);
      row.append(fig);
      return fig;
    });
    el.append(head, row);
    return { el, fit: () => fitText(head, 1), ...one((t0) => {
      rise(head, t0);
      figs.forEach((fig, k) => {
        const at = t0 + 380 + k * 160;
        const pic = fig.querySelector('.pic'), img = fig.querySelector('img'), cap = fig.querySelector('figcaption');
        from(pic, { opacity: 0, transform: 'translateY(60px)' }, { duration: 750, delay: at });
        from(img, { transform: 'scale(1.18)' }, { duration: 1600, delay: at, easing: 'cubic-bezier(.16,1,.3,1)' });
        if (cap) from(cap, { opacity: 0 }, { duration: 400, delay: at + 450 });
      });
    }) };
  }

  function quoteSlide(slide, i) {
    const el = frame(slide, i, 'k-quote');
    const mark = s('svg', { class: 'qmark', viewBox: '0 0 150 120', 'aria-hidden': 'true' });
    s('path', { fill: 'currentColor', d: 'M8 120V74C8 36 26 11 62 0l9 17C51 27 43 41 41 60h27v60zM86 120V74c0-38 18-63 54-74l9 17c-20 10-28 24-30 43h27v60z' }, mark);
    const quote = words(h('blockquote', {}), slide.quote);
    const by = h('p', { class: 'by', text: slide.by });
    el.append(h('div', { class: 'stack' }, mark, quote, by));
    return { el, fit: () => fitText(quote, 4), ...one((t0) => {
      from(mark, { opacity: 0, transform: `${DIR === 'rtl' ? 'scaleX(-1) ' : ''}scale(.5)` }, { duration: 600, delay: t0, easing: POP });
      rise(quote, t0 + 250, 45);
      const n = quote.querySelectorAll('.w').length;
      from(by, { opacity: 0, transform: `translateX(${40 * SIGN}px)` }, { duration: 600, delay: t0 + 550 + n * 45 });
    }) };
  }

  function timelineSlide(slide, i) {
    const el = frame(slide, i, 'k-timeline');
    const head = words(h('h1', { class: 'headline' }), slide.headline);
    const tl = h('div', { class: 'tl' });
    tl.style.setProperty('--n', String(slide.items.length));
    const fill = h('i');
    tl.append(h('div', { class: 'axis', 'aria-hidden': 'true' }, fill));
    const evs = slide.items.map((it, n) => {
      const ev = h('div', { class: `ev${n === slide.highlight ? ' hi' : ''}` },
        h('span', { class: 'date', text: it.date }), h('span', { class: 'pin', 'aria-hidden': 'true' }),
        h('p', { class: 'title', text: it.title }), it.detail ? h('p', { class: 'detail', text: it.detail }) : null);
      tl.append(ev);
      return ev;
    });
    el.append(head, tl);
    return { el, fit: () => { fitText(head, 1); evs.forEach((ev) => fitText(ev.querySelector('.title'), 3)); }, ...one((t0) => {
      rise(head, t0);
      const span = 1500;
      // The line draws in reading order; each event lands as the line reaches it.
      from(fill, { transform: 'scaleX(0)' }, { duration: span, delay: t0 + 300, easing: 'cubic-bezier(.45,0,.25,1)' });
      evs.forEach((ev, n) => {
        const at = t0 + 300 + span * (n / Math.max(1, evs.length - 1)) * .9;
        from(ev.querySelector('.pin'), { transform: 'scale(0)' }, { duration: 450, delay: at, easing: POP });
        from(ev.querySelector('.date'), { opacity: 0, transform: 'translateY(16px)' }, { duration: 450, delay: at });
        [ev.querySelector('.title'), ev.querySelector('.detail')].filter(Boolean)
          .forEach((x, k) => from(x, { opacity: 0, transform: 'translateY(-14px)' }, { duration: 500, delay: at + 120 + k * 110 }));
      });
      const hi = evs[slide.highlight];
      if (hi) play(hi.querySelector('.pin'), [{ transform: 'scale(1)' }, { transform: 'scale(1.35)' }, { transform: 'scale(1)' }], { duration: 700, delay: t0 + 300 + span + 250, easing: IN_OUT, fill: 'none' });
    }) };
  }

  function stepsSlide(slide, i) {
    const each = slide.reveal === 'each';
    const el = frame(slide, i, `k-steps${each ? ' each' : ''}`);
    const head = words(h('h1', { class: 'headline' }), slide.headline);
    const flow = h('div', { class: 'flow' });
    const boxes = [], arrows = [];
    slide.items.forEach((it, n) => {
      if (n) {
        const a = h('div', { class: 'arrow', 'data-from': String(n), 'aria-hidden': 'true' });
        const svg = s('svg', { viewBox: '0 0 56 40' }, a);
        s('path', { d: 'M3 20H50M34 5l16 15-16 15', fill: 'none', stroke: 'currentColor', 'stroke-width': 5, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', pathLength: 1 }, svg);
        flow.append(a);
        arrows[n] = a;
      }
      const box = h('div', { class: `box${n === slide.highlight ? ' hi' : ''}`, 'data-from': String(n) },
        h('span', { class: 'num', text: String(n + 1) }), h('p', { class: 'title', text: it.title }), it.detail ? h('p', { class: 'detail', text: it.detail }) : null);
      flow.append(box);
      boxes[n] = box;
    });
    el.append(head, flow);
    const show = (n, at) => {
      if (arrows[n]) {
        from(arrows[n], { opacity: 0 }, { duration: 150, delay: at });
        from(arrows[n].querySelector('path'), { strokeDashoffset: 1 }, { duration: 450, delay: at, easing: IN_OUT });
      }
      from(boxes[n], { opacity: 0, transform: `translateX(${50 * SIGN}px)` }, { duration: 600, delay: at + (arrows[n] ? 300 : 0) });
    };
    const stage = [(t0) => { rise(head, t0); if (each) show(0, t0 + 400); else boxes.forEach((_, n) => show(n, t0 + 400 + n * 420)); }];
    const quiet = [() => {}];
    if (each) for (let n = 1; n < boxes.length; n++) { stage.push(() => show(n, 0)); quiet.push(() => fade([boxes[n], arrows[n]])); }
    return { el, steps: stage.length, stage, quiet, fit: () => { fitText(head, 1); boxes.forEach((b) => fitText(b.querySelector('.title'), 2)); } };
  }

  const KINDS = { title: titleSlide, statement: statementSlide, number: numberSlide, quote: quoteSlide, photo: photoSlide, gallery: gallerySlide, trend: trendSlide,
    bars: barsSlide, compare: compareSlide, evidence: evidenceSlide, timeline: timelineSlide, steps: stepsSlide, list: listSlide };

  // ---- build the stage ----------------------------------------------------------------
  document.documentElement.lang = deck.lang || (DIR === 'rtl' ? 'he' : 'en');
  document.documentElement.dir = DIR;
  if (options.embed) document.body.classList.add('embed');
  const viewer = h('main', { id: 'viewer', 'aria-label': deck.title });
  const stage = h('div', { id: 'stage' });
  if (deck.theme && deck.theme !== 'violet') stage.dataset.theme = deck.theme;
  if (deck.logo) {
    const tone = deck.logo.plate === true ? 'plate' : deck.logo.plate === false ? 'bare' : (deck.logo.tone || 'dark');
    stage.dataset.logo = tone;
  }
  viewer.append(stage);
  document.body.append(viewer);
  const built = deck.slides.map((slide, n) => {
    const b = (KINDS[slide.kind] || statementSlide)(slide, n);
    stage.append(b.el);
    return b;
  });
  const beats = [];
  built.forEach((b, si) => { for (let st = 0; st < b.steps; st++) beats.push([si, st]); });
  let beat = 0;
  if (Number.isInteger(options.slide)) {
    const at = beats.findIndex(([si]) => si === options.slide);
    beat = at < 0 ? 0 : (options.static ? at + built[options.slide].steps - 1 : at);
  }
  if (Number.isInteger(options.beat)) beat = Math.max(0, Math.min(beats.length - 1, options.beat));

  // ---- controls -----------------------------------------------------------------------
  const btn = (text, attrs = {}) => h('button', { type: 'button', text, ...attrs });
  const quietBtn = btn('Quiet', { lang: 'en' }), stageBtn = btn('Stage', { lang: 'en' });
  const motionBtn = btn(T.motion), replayBtn = btn(T.replay), fsBtn = btn(T.full, { class: 'fs', title: 'F' });
  const prevBtn = btn(T.prev, { title: '← / Page Up' }), nextBtn = btn(T.next, { class: 'primary', title: 'Space / → / Page Down' });
  const status = h('span', { class: 'status', role: 'status', 'aria-live': 'polite' });
  const tools = h('nav', { class: 'tools', 'aria-label': T.controls },
    h('div', { class: 'seg', role: 'group', 'aria-label': T.level, dir: 'ltr' }, quietBtn, stageBtn),
    motionBtn, replayBtn, fsBtn, prevBtn, status, nextBtn);
  document.body.append(tools);

  let fittedMode = null, fontsReady = false;
  const refit = () => { fittedMode = mode; built.forEach((b) => b.fit && b.fit()); };
  function render() {
    const [cur, st] = beats[beat];
    stage.dataset.mode = mode;
    if (fontsReady && fittedMode !== mode) refit();
    stage.dataset.motion = reduceMotion ? 'reduce' : 'full';
    built.forEach((b, si) => {
      b.el.classList.toggle('on', si === cur);
      b.el.dataset.step = String(si === cur ? st : (si < cur ? b.steps - 1 : 0));
      b.el.inert = si !== cur;
      b.el.setAttribute('aria-hidden', String(si !== cur));
    });
    quietBtn.setAttribute('aria-pressed', String(mode === 'quiet'));
    stageBtn.setAttribute('aria-pressed', String(mode === 'stage'));
    motionBtn.setAttribute('aria-pressed', String(reduceMotion));
    replayBtn.disabled = reduceMotion;
    prevBtn.disabled = beat === 0;
    nextBtn.disabled = beat === beats.length - 1;
    const b = built[cur];
    status.textContent = T.slide(cur + 1, built.length) + (b.steps > 1 ? `, ${T.step(st + 1, b.steps)}` : '');
    document.body.dataset.beat = String(beat);
  }

  // Moving to a new slide. Stage opens the next slide out of the previous slide's spotlight
  // point when there is one (the data point the next slide explains), or carries it in from
  // the reading side. Quiet fades.
  function changeSlide(prev, next) {
    if (mode === 'quiet') {
      play(next.el, [{ opacity: 0 }, { opacity: 1 }], { duration: 260 });
      return 120;
    }
    prev.el.classList.add('leaving');
    cleanups.push(() => prev.el.classList.remove('leaving'));
    const point = prev.handoff && prev.handoff(prev.steps - 1);
    const done = () => { if (beats[beat][0] === built.indexOf(next)) stopTransition(prev); };
    if (point && next.takesHandoff) {
      const at = `${point.x}px ${point.y}px`;
      prev.el.style.transformOrigin = at;
      cleanups.push(() => { prev.el.style.transformOrigin = ''; });
      play(point.dot, [{ transform: 'scale(1)', easing: 'ease-in' }, { transform: 'scale(2.4)', offset: .2 }, { transform: 'scale(2.4)' }], { duration: 1250, fill: 'none' });
      play(prev.el, [{ transform: 'scale(1)' }, { transform: 'scale(1.2)' }], { duration: 1050, delay: 200, easing: IN_OUT, fill: 'forwards' });
      play(next.el, [{ clipPath: `circle(0px at ${at})` }, { clipPath: `circle(2300px at ${at})` }], { duration: 1050, delay: 200, easing: IN_OUT }).finished.then(done, () => {});
      return 1000;
    }
    play(prev.el, [{ transform: 'none', opacity: 1 }, { transform: `translateX(${230 * SIGN}px)`, opacity: 0 }], { duration: 300, easing: 'cubic-bezier(.5,0,.75,0)', fill: 'forwards' });
    play(next.el, [
      { transform: `translateX(${-230 * SIGN}px)`, opacity: 0, offset: 0 },
      { transform: `translateX(${-230 * SIGN}px)`, opacity: .35, offset: .01, easing: 'cubic-bezier(.25,1,.5,1)' },
      { transform: 'none', opacity: 1 },
    ], { duration: 420, delay: 290 }).finished.then(done, () => {});
    return 380;
  }
  function stopTransition(prev) {
    for (const a of [...running]) if (a.effect && a.effect.target === prev.el) { a.cancel(); running.delete(a); }
    prev.el.classList.remove('leaving');
    prev.el.style.transformOrigin = '';
  }

  function enter(prevBeat) {
    if (reduceMotion) return;
    const [si, st] = beats[beat];
    const b = built[si];
    let t0 = 0;
    if (prevBeat != null && beats[prevBeat][0] !== si) t0 = changeSlide(built[beats[prevBeat][0]], b);
    if (mode === 'stage') b.stage[st](t0);
    else b.quiet[st](t0);
  }
  function go(to) {
    const next = Math.max(0, Math.min(beats.length - 1, to));
    if (next === beat) return;
    const forward = next === beat + 1, prevBeat = beat;
    stopAll();
    built.forEach((b) => b.clear && b.clear());
    beat = next;
    render();
    if (forward) enter(prevBeat);
  }
  function replay() {
    stopAll();
    render();
    const prevBeat = beat > 0 && beats[beat - 1][0] !== beats[beat][0] && beats[beat][1] === 0 ? beat - 1 : null;
    enter(prevBeat);
  }
  function fit() { stage.style.setProperty('--fit', Math.min(viewer.clientWidth / 1920, viewer.clientHeight / 1080)); }
  function setImmersive(on) {
    document.body.classList.toggle('immersive', on);
    fsBtn.textContent = on ? T.exitFull : T.full;
  }
  async function toggleFullscreen() {
    if (document.fullscreenElement) return document.exitFullscreen();
    if (document.body.classList.contains('immersive')) return setImmersive(false);
    try { await viewer.requestFullscreen(); } catch { setImmersive(true); }
  }
  function setMode(next) {
    mode = next;
    if (!options.embed) history.replaceState(null, '', `#${mode}`);
    replay();
  }

  quietBtn.onclick = () => setMode('quiet');
  stageBtn.onclick = () => setMode('stage');
  motionBtn.title = 'M';
  motionBtn.disabled = Boolean(options.static);
  motionBtn.onclick = () => { reduceMotion = !reduceMotion; replay(); };
  replayBtn.onclick = replay;
  prevBtn.onclick = () => go(beat - 1);
  nextBtn.onclick = () => go(beat + 1);
  fsBtn.onclick = toggleFullscreen;
  stage.addEventListener('click', (e) => { if (!options.static && !e.target.closest('.hit')) go(beat + 1); });
  document.addEventListener('keydown', (e) => {
    if (options.static || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
    const { key } = e;
    if (key === ' ' && e.target.closest('button')) return;
    const steps = { ' ': e.shiftKey ? -1 : 1, ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1 };
    if (Object.hasOwn(steps, key)) { e.preventDefault(); go(beat + steps[key]); }
    else if (key === 'Home' || key === 'End') { e.preventDefault(); go(key === 'Home' ? 0 : beats.length - 1); }
    else if (key.toLowerCase() === 'm') { e.preventDefault(); motionBtn.click(); }
    else if (key.toLowerCase() === 'f' && !options.embed) { e.preventDefault(); toggleFullscreen(); }
    else if (key === 'Escape' && document.body.classList.contains('immersive')) setImmersive(false);
  });
  // A host page (a studio, a test) may drive the deck: {deck: 'mode'|'replay'|'next'|'go', ...}.
  window.addEventListener('message', (e) => {
    if (e.source !== window.parent || !e.data || typeof e.data !== 'object') return;
    if (e.data.deck === 'mode' && (e.data.mode === 'quiet' || e.data.mode === 'stage')) setMode(e.data.mode);
    if (e.data.deck === 'replay') { stopAll(); beat = beats.findIndex(([si]) => si === beats[beat][0]); render(); enter(null); }
    if (e.data.deck === 'next') go(beat + 1);
  });

  new ResizeObserver(fit).observe(viewer);
  fit();
  render();
  window.SlideDeck = {
    get beat() { return beat; }, get beats() { return beats.length; }, get mode() { return mode; },
    go, stopAll, running, replay, setMode: (m) => { mode = m; stopAll(); render(); },
    setMotion: (on) => { reduceMotion = !on; stopAll(); render(); }, beatsOf: () => beats.map(([si, st]) => ({ slide: si, step: st, kind: deck.slides[si].kind })),
  };
  document.fonts.ready.then(() => { fontsReady = true; refit(); render(); document.body.dataset.ready = '1'; enter(null); });
})();
