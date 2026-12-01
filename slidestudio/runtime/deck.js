/* Slide Studio deck runtime. Reads the deck from <script id="deck-data" type="application/json">
   and renders it. Text from the deck is only ever set with textContent. */
(() => {
  'use strict';
  const DATA = JSON.parse(document.getElementById('deck-data').textContent);
  const deck = DATA.deck, images = DATA.images || {}, options = DATA.options || {};
  const SVGNS = 'http://www.w3.org/2000/svg';
  const reduceQuery = matchMedia('(prefers-reduced-motion: reduce)');
  const wanted = location.hash.slice(1);
  let mode = wanted === 'quiet' || wanted === 'stage' ? wanted : (options.mode === 'quiet' ? 'quiet' : 'stage');
  let reduceMotion = Boolean(options.static) || reduceQuery.matches;

  // ---- tiny DOM helpers -------------------------------------------------------------
  function h(tag, attrs = {}, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === 'text') node.textContent = v; else node.setAttribute(k, v);
    }
    for (const kid of kids) node.append(kid);
    return node;
  }
  function s(tag, attrs = {}, parent, text) {
    const node = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (text != null) node.textContent = text;
    if (parent) parent.append(node);
    return node;
  }
  // Each word becomes an inline-block (so it can move) that keeps the slide's RTL direction:
  // "Pulse:" then shows its colon on the reading side. Only signed numbers like "+25" need LTR.
  function words(el, text) {
    String(text).split(/(\s+)/).forEach((part) => {
      if (!part) return;
      if (/^\s+$/.test(part)) el.append(part);
      else el.append(h('span', { class: 'w', dir: /^[+\-−]?[\d.,]+%?$/.test(part) ? 'ltr' : null, text: part }));
    });
    return el;
  }
  const fmt = (v) => `${Math.round(v * 10) / 10}`;
  const pathOf = (pts) => 'M' + pts.map((p) => `${p.x},${p.y}`).join('L');
  const rtl = { direction: 'rtl' };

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
  function tween(duration, update, { delay = 0, ease = easeInOut, done } = {}) {
    let id = 0, over = false;
    const start = performance.now() + delay;
    const handle = { cancel() { if (over) return; over = true; cancelAnimationFrame(id); running.delete(handle); if (done) done(); } };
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
    const el = h('section', { class: `slide ${kind}`, 'data-step': '0', 'aria-roledescription': 'שקף', 'aria-label': `שקף ${i + 1}` });
    if (kind !== 'k-title') el.append(h('header', { class: 'mast' }, h('span', { text: deck.title })));
    const sources = h('span', { class: 'sources' });
    if (slide.sources && slide.sources.length) {
      sources.append('מקור: ');
      slide.sources.forEach((f, n) => { if (n) sources.append(', '); sources.append(h('bdi', { dir: 'ltr', text: f })); });
    }
    el.append(h('footer', { class: 'foot' }, sources, h('span', { dir: 'ltr', text: `${slide.number || i + 1} / ${deck.total || deck.slides.length}` })));
    return el;
  }

  // ---- slide kinds --------------------------------------------------------------------
  function titleSlide(slide, i) {
    const el = frame(slide, i, 'k-title');
    const head = words(h('h1', { class: 'headline' }), slide.headline);
    const rule = h('div', { class: 'rule', 'aria-hidden': 'true' });
    const sub = h('p', { class: 'sub', text: slide.sub || '' });
    el.append(head, rule, sub);
    return {
      el, steps: 1,
      stage: [(t0) => {
        head.querySelectorAll('.w').forEach((w, n) => from(w, { transform: 'translateY(55%)', opacity: 0 }, { duration: 650, delay: t0 + n * 70 }));
        from(rule, { transform: 'scaleX(0)' }, { duration: 700, delay: t0 + 350, easing: IN_OUT });
        from(sub, { opacity: 0, transform: 'translateY(16px)' }, { duration: 600, delay: t0 + 550 });
      }],
      quiet: [() => {}],
    };
  }

  function trendSlide(slide, i) {
    const el = frame(slide, i, 'k-trend');
    const head = words(h('h1', { class: 'headline' }), slide.headline);
    const title = h('p', { class: 'chart-title', text: slide.chartTitle || '' });
    const unit = slide.unit || '';
    const values = slide.series.map((p) => p.value);
    const rawTop = Math.max(...values) * 1.12;
    const stepSize = [1, 2, 5, 10, 20, 25, 50, 100, 200, 500, 1000].find((n) => rawTop / n <= 5) || Math.ceil(rawTop / 5);
    const top = Math.ceil(rawTop / stepSize) * stepSize;
    const yOf = (v) => 560 - v * (520 / top);
    const gap = 1220 / Math.max(1, slide.series.length - 1);
    const pts = slide.series.map((p, n) => ({ ...p, x: 120 + gap * n, y: yOf(p.value) }));
    const first = pts[0], last = pts[pts.length - 1];
    const hasGain = last.value !== first.value;
    const [ja, jb] = slide.jump || [];
    const hasJump = hasGain && Number.isInteger(ja) && pts[jb];
    const plot = s('svg', { class: 'plot', viewBox: '0 0 1680 670', role: 'img', 'aria-label': `${slide.chartTitle}: ${pts.map((p) => `${p.label} ${fmt(p.value)}${unit}`).join(', ')}` });
    el.append(head, title, plot);

    for (let v = 0; v <= top + 1e-9; v += stepSize) {
      s('line', { class: 'grid', x1: 100, x2: 1360, y1: yOf(v), y2: yOf(v) }, plot);
      s('text', { class: 'tick', x: 84, y: yOf(v) + 9, 'text-anchor': 'end' }, plot, `${fmt(v)}${unit}`);
    }
    for (const p of pts) s('text', { class: 'month', x: p.x, y: 610, 'text-anchor': 'middle', ...rtl }, plot, p.label);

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
      const mid = (first.y + last.y) / 2, delta = last.value - first.value;
      gainNum = s('text', { class: 'gain-num gain', x: 1470, y: mid + 20 }, plot, `${delta > 0 ? '+' : ''}${fmt(delta)}`);
      gainUnit = s('text', { class: 'gain-unit gain', x: 1470, y: mid + 94, 'text-anchor': 'end', ...rtl }, plot, slide.gainUnit || '');
      gainSpan = s('text', { class: 'gain-span gain', x: 1470, y: mid + 134, 'text-anchor': 'end', ...rtl }, plot, slide.gainSpan || '');
    }
    let event, flag, jumpPath, focusVals = [], jumpNum, jumpUnit;
    const a = hasJump ? pts[ja] : null, b = hasJump ? pts[jb] : null;
    if (hasJump) {
      event = s('line', { class: 'event focus', x1: b.x, x2: b.x, y1: 74, y2: 560 }, plot);
      event.style.transformOrigin = `${b.x}px 74px`;
      flag = s('text', { class: 'flag focus', x: b.x - 14, y: 58, 'text-anchor': 'start', ...rtl }, plot, slide.question || '');
    }
    const trace = s('path', { class: 'trace', d: pathOf(pts), pathLength: 1 }, plot);
    if (hasJump) jumpPath = s('path', { class: 'jump focus', d: pathOf([a, b]), pathLength: 1 }, plot);
    const dots = pts.map((p, n) => s('circle', { class: hasJump && (n === ja || n === jb) ? 'dot key' : 'dot', cx: p.x, cy: p.y, r: 10 }, plot));
    const ends = [
      s('text', { class: 'val ends', x: first.x, y: first.y + 56, 'text-anchor': 'middle' }, plot, `${fmt(first.value)}${unit}`),
      s('text', { class: 'val ends', x: last.x, y: last.y - 30, 'text-anchor': 'middle' }, plot, `${fmt(last.value)}${unit}`),
    ];
    if (hasJump) {
      focusVals = [
        s('text', { class: 'val focus', x: a.x + 18, y: a.y + 50 }, plot, `${fmt(a.value)}${unit}`),
        s('text', { class: 'val focus', x: b.x + 18, y: b.y + 42 }, plot, `${fmt(b.value)}${unit}`),
      ];
      const jx = a.x + .22 * (b.x - a.x), delta = b.value - a.value;
      jumpNum = s('text', { class: 'jump-num focus', x: jx, y: b.y, 'text-anchor': 'end' }, plot, `${delta > 0 ? '+' : ''}${fmt(delta)}`);
      jumpUnit = s('text', { class: 'jump-unit focus', x: jx, y: b.y + 46, 'text-anchor': 'start', ...rtl }, plot, slide.jumpUnit || '');
    }
    const tip = s('g', { class: 'tip', 'aria-hidden': 'true' }, plot);
    const tipText = s('text', { y: -30, 'text-anchor': 'middle' }, tip);

    // Hover and keyboard readout: the value is always also in the labels and the source table.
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
      head.querySelectorAll('.w').forEach((w, n) => from(w, { transform: 'translateY(55%)', opacity: 0 }, { duration: 620, delay: t0 + n * 70 }));
      fade([title, ...plot.querySelectorAll('.tick, .grid, .month')], { duration: 500, delay: t0 + 250 });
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
        tween(750, (p) => { gainNum.textContent = `${delta > 0 ? '+' : ''}${fmt(Math.round(delta * p))}`; },
          { delay: 350, ease: easeOut, done: () => { gainNum.textContent = final; } });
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
      el, steps: stage.length, stage, quiet, clear,
      // The point the next slide opens from, once the jump is on screen.
      handoff: (step) => hasJump && step === stage.length - 1 ? { x: 120 + b.x, y: 300 + b.y, dot: dots[jb] } : null,
    };
  }

  function evidenceSlide(slide, i) {
    const el = frame(slide, i, 'k-evidence');
    const fig = h('figure', { class: 'shot' });
    let ring, cursor, scale = 1;
    if (slide.image && images[slide.image] && slide.imageSize) {
      const [w, hgt] = slide.imageSize;
      scale = Math.min(1000 / w, 650 / hgt);
      const box = h('div', { class: 'frame' });
      box.style.width = `${w * scale}px`; box.style.height = `${hgt * scale}px`;
      box.append(h('img', { src: images[slide.image], alt: slide.caption || slide.image }));
      if (slide.focus && slide.highlight !== false) {
        const f = slide.focus, pad = 10;
        ring = s('svg', { class: 'ring', 'aria-hidden': 'true' });
        Object.assign(ring.style, { left: `${f.x * scale - pad}px`, top: `${f.y * scale - pad}px`, width: `${f.w * scale + 2 * pad}px`, height: `${f.h * scale + 2 * pad}px` });
        s('rect', { x: 3, y: 3, width: f.w * scale + 2 * pad - 6, height: f.h * scale + 2 * pad - 6, rx: 16, pathLength: 1 }, ring);
        box.append(ring);
      }
      fig.append(box);
      if (slide.click && slide.focus && slide.highlight !== false) {
        cursor = s('svg', { class: 'cursor', viewBox: '0 0 40 48', 'aria-hidden': 'true' });
        s('path', { d: 'M3 2v38l10-9 7 15 7-3-7-15h14z', fill: '#fff', stroke: '#15112b', 'stroke-width': 2.5, 'stroke-linejoin': 'round' }, cursor);
        cursor.style.left = `${100 + slide.click.x * scale}px`;
        cursor.style.top = `${150 + slide.click.y * scale}px`;
      }
    }
    fig.append(h('figcaption', { text: slide.caption || '' }));
    const head = h('h2', { class: slide.headline.length > 24 ? 'long' : null, text: slide.headline });
    const body = h('p', { class: 'body', text: slide.body || '' });
    const caveat = h('p', { class: 'caveat', text: slide.caveat || '' });
    const story = h('div', { class: 'story' }, head, body, caveat);
    let sJump;
    if (slide.spark) {
      const sp = slide.spark, top = Math.max(...sp.series.map((p) => p.value)) * 1.1;
      const pts = sp.series.map((p, n) => ({ ...p, x: 30 + (520 / Math.max(1, sp.series.length - 1)) * n, y: 170 - p.value * (150 / top) }));
      const svg = s('svg', { class: 'spark', viewBox: '0 0 580 200', 'aria-hidden': 'true' });
      s('path', { class: 's-line', d: pathOf(pts) }, svg);
      const [ja, jb] = sp.jump;
      sJump = s('path', { class: 's-jump', d: pathOf([pts[ja], pts[jb]]), pathLength: 1 }, svg);
      for (const n of [ja, jb]) s('circle', { class: 's-dot', cx: pts[n].x, cy: pts[n].y, r: 7 }, svg);
      s('text', { class: 's-val', x: pts[ja].x, y: pts[ja].y + 36, 'text-anchor': 'middle' }, svg, `${fmt(pts[ja].value)}${sp.unit || ''}`);
      s('text', { class: 's-val', x: pts[jb].x, y: pts[jb].y - 16, 'text-anchor': 'middle' }, svg, `${fmt(pts[jb].value)}${sp.unit || ''}`);
      for (const n of [ja, jb]) s('text', { class: 's-month', x: pts[n].x, y: 198, 'text-anchor': 'middle', ...rtl }, svg, pts[n].label);
      story.append(h('div', { class: 'chip' }, h('p', { text: slide.sparkTitle || '' }), svg));
    }
    el.append(fig, story);
    if (cursor) el.append(cursor);
    const chip = story.querySelector('.chip');
    return {
      el, steps: 1, takesHandoff: true,
      stage: [(t0) => {
        from(body, { opacity: 0, transform: 'translateY(18px)' }, { duration: 500, delay: t0 + 50 });
        from(caveat, { opacity: 0, transform: 'translateY(18px)' }, { duration: 500, delay: t0 + 150 });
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
    const list = h('ol', { class: 'items' });
    (slide.items || []).forEach((item) => list.append(h('li', { text: item })));
    el.append(head, list);
    return {
      el, steps: 1,
      stage: [(t0) => {
        head.querySelectorAll('.w').forEach((w, n) => from(w, { transform: 'translateY(55%)', opacity: 0 }, { duration: 620, delay: t0 + n * 60 }));
        list.querySelectorAll('li').forEach((li, n) => from(li, { opacity: 0, transform: 'translateX(60px)' }, { duration: 600, delay: t0 + 450 + n * 160 }));
      }],
      quiet: [() => {}],
    };
  }

  const KINDS = { title: titleSlide, trend: trendSlide, evidence: evidenceSlide, list: listSlide };

  // ---- build the stage ----------------------------------------------------------------
  document.documentElement.lang = deck.lang || 'he';
  document.documentElement.dir = 'rtl';
  if (options.embed) document.body.classList.add('embed');
  const viewer = h('main', { id: 'viewer', 'aria-label': deck.title });
  const stage = h('div', { id: 'stage' });
  viewer.append(stage);
  document.body.append(viewer);
  const built = deck.slides.map((slide, n) => {
    const make = KINDS[slide.kind];
    const b = make ? make(slide, n) : titleSlide({ ...slide, sub: '' }, n);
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

  // ---- controls -----------------------------------------------------------------------
  const btn = (text, attrs = {}) => h('button', { type: 'button', text, ...attrs });
  const quietBtn = btn('Quiet', { lang: 'en' }), stageBtn = btn('Stage', { lang: 'en' });
  const motionBtn = btn('הפחתת תנועה'), replayBtn = btn('הפעלה חוזרת'), fsBtn = btn('מסך מלא', { class: 'fs', title: 'F' });
  const prevBtn = btn('הקודם', { title: '← / Page Up' }), nextBtn = btn('הבא', { class: 'primary', title: 'Space / → / Page Down' });
  const status = h('span', { class: 'status', role: 'status', 'aria-live': 'polite' });
  const tools = h('nav', { class: 'tools', 'aria-label': 'שליטה במצגת' },
    h('div', { class: 'seg', role: 'group', 'aria-label': 'רמת עיצוב', dir: 'ltr' }, quietBtn, stageBtn),
    motionBtn, replayBtn, fsBtn, prevBtn, status, nextBtn);
  document.body.append(tools);

  function render() {
    const [cur, st] = beats[beat];
    stage.dataset.mode = mode;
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
    status.textContent = `שקף ${cur + 1} מתוך ${built.length}` + (b.steps > 1 ? `, שלב ${st + 1} מתוך ${b.steps}` : '');
    document.body.dataset.beat = String(beat);
  }

  // Moving to a new slide. Stage opens the next slide from the previous slide's handoff point
  // when it has one (the data point that explains it), or carries it in from the reading side.
  function changeSlide(prev, next) {
    if (mode === 'quiet') {
      play(next.el, [{ opacity: 0 }, { opacity: 1 }], { duration: 260 });
      return 120;
    }
    prev.el.classList.add('leaving');
    cleanups.push(() => prev.el.classList.remove('leaving'));
    const point = prev.handoff && prev.handoff(prev.steps - 1);
    if (point && next.takesHandoff) {
      const at = `${point.x}px ${point.y}px`;
      prev.el.style.transformOrigin = at;
      cleanups.push(() => { prev.el.style.transformOrigin = ''; });
      play(point.dot, [{ transform: 'scale(1)', easing: 'ease-in' }, { transform: 'scale(2.4)', offset: .2 }, { transform: 'scale(2.4)' }], { duration: 1250, fill: 'none' });
      play(prev.el, [{ transform: 'scale(1)' }, { transform: 'scale(1.2)' }], { duration: 1050, delay: 200, easing: IN_OUT, fill: 'forwards' });
      play(next.el, [{ clipPath: `circle(0px at ${at})` }, { clipPath: `circle(2300px at ${at})` }], { duration: 1050, delay: 200, easing: IN_OUT })
        .finished.then(() => { if (beats[beat][0] === built.indexOf(next)) stopTransition(prev); }, () => {});
      return 1000;
    }
    play(prev.el, [{ transform: 'none', opacity: 1 }, { transform: 'translateX(230px)', opacity: 0 }], { duration: 300, easing: 'cubic-bezier(.5,0,.75,0)', fill: 'forwards' });
    play(next.el, [
      { transform: 'translateX(-230px)', opacity: 0, offset: 0 },
      { transform: 'translateX(-230px)', opacity: .35, offset: .01, easing: 'cubic-bezier(.25,1,.5,1)' },
      { transform: 'none', opacity: 1 },
    ], { duration: 420, delay: 290 }).finished.then(() => { if (beats[beat][0] === built.indexOf(next)) stopTransition(prev); }, () => {});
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
    if (prevBeat != null) {
      // Replay the way in from the previous slide's final state.
      const prev = built[beats[prevBeat][0]];
      prev.el.dataset.step = String(prev.steps - 1);
    }
    enter(prevBeat);
  }
  function fit() {
    stage.style.setProperty('--fit', Math.min(viewer.clientWidth / 1920, viewer.clientHeight / 1080));
  }
  function setImmersive(on) {
    document.body.classList.toggle('immersive', on);
    fsBtn.textContent = on ? 'יציאה מתצוגת במה' : 'מסך מלא';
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
  motionBtn.onclick = () => { reduceMotion = !reduceMotion; stopAll(); render(); };
  if (!options.static) reduceQuery.addEventListener('change', (e) => { reduceMotion = e.matches; stopAll(); render(); });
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
    else if (key.toLowerCase() === 'f' && !options.embed) { e.preventDefault(); toggleFullscreen(); }
    else if (key === 'Escape' && document.body.classList.contains('immersive')) setImmersive(false);
  });
  // A parent page (the studio) may drive a preview: {deck: 'mode', mode} or {deck: 'replay'}.
  window.addEventListener('message', (e) => {
    if (e.source !== window.parent || !e.data || typeof e.data !== 'object') return;
    if (e.data.deck === 'mode' && (e.data.mode === 'quiet' || e.data.mode === 'stage')) setMode(e.data.mode);
    if (e.data.deck === 'replay') { stopAll(); beat = beats.findIndex(([si]) => si === beats[beat][0]); render(); enter(null); }
    if (e.data.deck === 'next') go(beat + 1);
  });

  new ResizeObserver(fit).observe(viewer);
  fit();
  render();
  window.SlideDeck = { get beat() { return beat; }, get beats() { return beats.length; }, get mode() { return mode; }, go, stopAll, running };
  document.fonts.ready.then(() => { document.body.dataset.ready = '1'; enter(null); });
})();
