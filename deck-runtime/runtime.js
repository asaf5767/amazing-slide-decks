/* Deck runtime: navigation, click-builds and one orchestrated entrance per slide.
   Slides describe motion declaratively; Claude never writes animation code:
     data-anim="rise|fade|scale|wipe|draw|count|slide"  data-delay="0.2" (s)  data-step="1"
   ?slide=N&static=1 renders slide N fully built with no motion (for checks and PDF). */
(function (root) {
  'use strict';
  const STAGE_W = 1920, STAGE_H = 1080;

  const core = {
    start(steps) { return { steps: steps.slice(), slide: 0, step: 0 }; },
    next(s) {
      if (s.step < s.steps[s.slide]) return { ...s, step: s.step + 1 };
      if (s.slide < s.steps.length - 1) return { ...s, slide: s.slide + 1, step: 0 };
      return s;
    },
    prev(s) {
      if (s.step > 0) return { ...s, step: s.step - 1 };
      if (s.slide > 0) return { ...s, slide: s.slide - 1, step: 0 };
      return s;
    },
    goto(s, i, where) {
      const slide = Math.max(0, Math.min(s.steps.length - 1, i));
      return { ...s, slide, step: where === 'end' ? s.steps[slide] : 0 };
    },
    action(key, dir) {
      if (key === 'PageDown' || key === ' ' || key === 'Enter' || key === 'ArrowDown') return 'next';
      if (key === 'PageUp' || key === 'Backspace' || key === 'ArrowUp') return 'prev';
      if (key === 'ArrowRight') return dir === 'rtl' ? 'prev' : 'next';
      if (key === 'ArrowLeft') return dir === 'rtl' ? 'next' : 'prev';
      if (key === 'Home') return 'first';
      if (key === 'End') return 'last';
      return null;
    },
    duration(d, reduced) { return reduced ? 0 : d; },
    fit(w, h) {
      const scale = Math.min(w / STAGE_W, h / STAGE_H);
      const r = (v) => Math.round(v * 1000) / 1000;
      return { scale, x: r((w - STAGE_W * scale) / 2), y: r((h - STAGE_H * scale) / 2) };
    },
  };

  const FROM = {
    rise: { y: 48, opacity: 0 },
    fade: { opacity: 0 },
    scale: { scale: 0.92, opacity: 0 },
    slide: { xPercent: 0, opacity: 0 },
    wipe: { clipPath: 'inset(0 100% 0 0)' },
  };

  function browser() {
    const doc = root.document;
    const stage = doc.querySelector('.deck-stage');
    if (!stage) return;
    const slides = Array.from(stage.querySelectorAll(':scope > .slide'));
    const dir = doc.documentElement.dir || 'ltr';
    const params = new URLSearchParams(root.location.search);
    const isStatic = params.get('static') === '1';
    const reduced = isStatic || (root.matchMedia && root.matchMedia('(prefers-reduced-motion: reduce)').matches);
    const gsap = root.gsap;
    const stepsOf = (el) => Math.max(0, ...Array.from(el.querySelectorAll('[data-step]')).map(n => +n.dataset.step || 0));
    let state = core.start(slides.map(stepsOf));
    const channel = root.BroadcastChannel ? new root.BroadcastChannel('deck-' + (doc.body.dataset.deck || 'x')) : null;
    const bar = doc.querySelector('.deck-progress');
    if (isStatic) doc.body.classList.add('static');

    function resize() {
      const f = core.fit(root.innerWidth, root.innerHeight);
      stage.style.transform = `translate(${f.x}px, ${f.y}px) scale(${f.scale})`;
    }

    function animate(nodes) {
      if (!gsap || reduced) return;
      const flip = dir === 'rtl' ? -1 : 1;
      nodes.forEach((el, k) => {
        const kind = el.dataset.anim;
        const delay = el.dataset.delay !== undefined ? +el.dataset.delay : 0.15 + k * 0.08;
        const d = core.duration(+el.dataset.duration || 0.8, reduced);
        if (kind === 'draw') {
          el.querySelectorAll('path, line, polyline, circle, rect').forEach(p => {
            const len = p.getTotalLength ? p.getTotalLength() : 1000;
            gsap.fromTo(p, { strokeDasharray: len, strokeDashoffset: len }, { strokeDashoffset: 0, duration: d * 1.6, delay, ease: 'power2.inOut' });
          });
        } else if (kind === 'count') {
          const target = parseFloat(el.dataset.to || el.textContent.replace(/[^\d.]/g, '')) || 0;
          const suffix = el.dataset.suffix || '', decimals = +(el.dataset.decimals || 0);
          const box = { v: 0 };
          gsap.to(box, { v: target, duration: d * 1.8, delay, ease: 'power3.out',
            onUpdate: () => { el.textContent = box.v.toFixed(decimals) + suffix; } });
        } else if (kind === 'slide') {
          gsap.from(el, { x: -80 * flip, opacity: 0, duration: d, delay, ease: 'power3.out' });
        } else if (kind === 'wipe') {
          gsap.fromTo(el, { clipPath: dir === 'rtl' ? 'inset(0 0 0 100%)' : 'inset(0 100% 0 0)' },
            { clipPath: 'inset(0 0% 0 0%)', duration: d * 1.2, delay, ease: 'power3.inOut' });
        } else if (FROM[kind]) {
          gsap.from(el, { ...FROM[kind], duration: d, delay, ease: 'power3.out' });
        }
      });
    }

    function render(prev) {
      slides.forEach((el, i) => el.classList.toggle('active', i === state.slide));
      const current = slides[state.slide];
      current.querySelectorAll('[data-step]').forEach(n => n.classList.toggle('step-hidden', +n.dataset.step > state.step));
      if (!prev || prev.slide !== state.slide) {
        animate(Array.from(current.querySelectorAll('[data-anim]')).filter(n => !n.dataset.step));
      } else if (state.step > prev.step) {
        animate(Array.from(current.querySelectorAll(`[data-step="${state.step}"][data-anim], [data-step="${state.step}"] [data-anim]`)));
      }
      if (bar) bar.style.width = ((state.slide + 1) / slides.length * 100) + '%';
      if (!isStatic) root.history.replaceState(null, '', '#' + (state.slide + 1));
      if (channel) channel.postMessage({ slide: state.slide, step: state.step, total: slides.length });
    }

    function apply(next) { const prev = state; state = next; if (prev !== next) render(prev); }

    root.addEventListener('keydown', (e) => {
      const a = core.action(e.key, dir);
      if (e.key === 'f' || e.key === 'F') { doc.fullscreenElement ? doc.exitFullscreen() : doc.documentElement.requestFullscreen(); return; }
      if (!a) return;
      e.preventDefault();
      if (a === 'next') apply(core.next(state));
      else if (a === 'prev') apply(core.prev(state));
      else if (a === 'first') apply(core.goto(state, 0));
      else if (a === 'last') apply(core.goto(state, slides.length - 1));
    });
    stage.addEventListener('click', (e) => {
      if (e.target.closest('a, button, [contenteditable]')) return;
      apply(core.next(state));
    });
    let touchX = null;
    root.addEventListener('touchstart', e => { touchX = e.touches[0].clientX; }, { passive: true });
    root.addEventListener('touchend', e => {
      if (touchX === null) return;
      const dx = e.changedTouches[0].clientX - touchX; touchX = null;
      if (Math.abs(dx) < 40) return;
      const forward = dir === 'rtl' ? dx > 0 : dx < 0;
      apply(forward ? core.next(state) : core.prev(state));
    });
    if (channel) channel.onmessage = (m) => { if (m.data && m.data.goto !== undefined) apply(core.goto(state, m.data.goto, m.data.where)); };
    root.addEventListener('resize', resize);

    const startAt = +(params.get('slide') || (root.location.hash || '#1').slice(1)) - 1 || 0;
    state = core.goto(state, startAt, isStatic ? 'end' : 'start');
    resize();
    render(null);
    root.DeckRuntime = { core, get state() { return state; }, go: (i, where) => apply(core.goto(state, i, where)), slides: slides.length };
  }

  if (typeof module !== 'undefined' && module.exports) module.exports = { core };
  else if (root.document) {
    if (root.document.readyState === 'loading') root.document.addEventListener('DOMContentLoaded', browser);
    else browser();
  }
  if (root) root.DeckRuntime = root.DeckRuntime || { core };
})(typeof window !== 'undefined' ? window : globalThis);
