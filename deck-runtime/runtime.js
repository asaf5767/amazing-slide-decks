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
    transition(name, forward, dir) {
      const sign = (forward ? 1 : -1) * (dir === 'rtl' ? -1 : 1);
      switch (name) {
        case 'none': return { in: {}, out: {}, duration: 0 };
        case 'push': return { in: { xPercent: 100 * sign }, out: { xPercent: -100 * sign }, duration: 0.7 };
        case 'zoom': return { in: { scale: 1.08, opacity: 0 }, out: { scale: 0.96, opacity: 0 }, duration: 0.6 };
        case 'wipe': return { in: { clipPath: sign > 0 ? 'inset(0 0 0 100%)' : 'inset(0 100% 0 0)' }, out: {}, duration: 0.7 };
        default: return { in: { opacity: 0 }, out: { opacity: 0 }, duration: 0.5 };
      }
    },
    sharedKeys(prev, next) { return prev.filter((k) => next.includes(k)); },
    splitWords(text) { return String(text).split(/\s+/).filter(Boolean); },
    fit(w, h) {
      const scale = Math.min(w / STAGE_W, h / STAGE_H);
      const r = (v) => Math.round(v * 1000) / 1000;
      return { scale, x: r((w - STAGE_W * scale) / 2), y: r((h - STAGE_H * scale) / 2) };
    },
  };

  const FROM = {
    'rise': { y: 48, opacity: 0 },
    'fade': { opacity: 0 },
    'scale': { scale: 0.92, opacity: 0 },
  };
  const AMBIENT = ['float', 'pulse', 'kenburns'];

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
    if (gsap) ['Flip', 'DrawSVGPlugin', 'MotionPathPlugin'].forEach((n) => root[n] && gsap.registerPlugin(root[n]));
    const flipSign = dir === 'rtl' ? -1 : 1;
    const stepsOf = (el) => Math.max(0, ...Array.from(el.querySelectorAll('[data-step]')).map(n => +n.dataset.step || 0));
    let state = core.start(slides.map(stepsOf));
    const channel = root.BroadcastChannel ? new root.BroadcastChannel('deck-' + (doc.body.dataset.deck || 'x')) : null;
    const bar = doc.querySelector('.deck-progress');
    const loops = new Map();
    if (isStatic) doc.body.classList.add('static');

    function resize() {
      const f = core.fit(root.innerWidth, root.innerHeight);
      stage.style.transform = `translate(${f.x}px, ${f.y}px) scale(${f.scale})`;
    }

    // Wrap every word of an element in .w > .wi (mask + mover). BDI runs and other inline
    // elements without text children stay whole; nested inline elements are split inside.
    function splitIntoWords(el) {
      if (el.dataset.split) return Array.from(el.querySelectorAll('.wi'));
      el.dataset.split = '1';
      const walk = (node) => {
        Array.from(node.childNodes).forEach((child) => {
          if (child.nodeType === 3) {
            const parts = child.textContent.split(/(\s+)/);
            const frag = doc.createDocumentFragment();
            parts.forEach((part) => {
              if (!part) return;
              if (/^\s+$/.test(part)) { frag.appendChild(doc.createTextNode(part)); return; }
              const w = doc.createElement('span'); w.className = 'w';
              const wi = doc.createElement('span'); wi.className = 'wi'; wi.textContent = part;
              w.appendChild(wi); frag.appendChild(w);
            });
            child.replaceWith(frag);
          } else if (child.nodeType === 1 && child.tagName !== 'BDI' && child.tagName !== 'BR' && !child.classList.contains('w')) {
            walk(child);
          } else if (child.nodeType === 1 && child.tagName === 'BDI') {
            const w = doc.createElement('span'); w.className = 'w';
            const wi = doc.createElement('span'); wi.className = 'wi';
            child.replaceWith(w); wi.appendChild(child); w.appendChild(wi);
          }
        });
      };
      walk(el);
      return Array.from(el.querySelectorAll('.wi'));
    }

    function ambient(el, kind) {
      if (loops.has(el)) return;
      let tween;
      if (kind === 'float') tween = gsap.to(el, { y: -16, duration: 3.2, yoyo: true, repeat: -1, ease: 'sine.inOut' });
      if (kind === 'pulse') tween = gsap.to(el, { scale: 1.04, duration: 1.6, yoyo: true, repeat: -1, ease: 'sine.inOut' });
      if (kind === 'kenburns') tween = gsap.fromTo(el, { scale: 1.14 }, { scale: 1, duration: 9, ease: 'none' });
      if (tween) loops.set(el, tween);
    }

    function animate(nodes) {
      if (!gsap || reduced) return;
      nodes.forEach((el, k) => {
        const kind = el.dataset.anim;
        const delay = el.dataset.delay !== undefined ? +el.dataset.delay : 0.15 + k * 0.1;
        const d = core.duration(+el.dataset.duration || 0.8, reduced);
        if (AMBIENT.includes(kind)) { gsap.delayedCall(delay, () => ambient(el, kind)); return; }
        if (kind === 'words') {
          gsap.from(splitIntoWords(el), { yPercent: 110, opacity: 0, duration: d, delay, stagger: 0.06, ease: 'power4.out' });
        } else if (kind === 'draw') {
          const strokes = el.querySelectorAll('path, line, polyline, polygon, circle, rect, ellipse');
          strokes.forEach((p) => {
            if (root.DrawSVGPlugin) gsap.from(p, { drawSVG: 0, duration: d * 1.6, delay, ease: 'power2.inOut' });
            else {
              const len = p.getTotalLength ? p.getTotalLength() : 1000;
              gsap.fromTo(p, { strokeDasharray: len, strokeDashoffset: len }, { strokeDashoffset: 0, duration: d * 1.6, delay, ease: 'power2.inOut' });
            }
          });
        } else if (kind === 'count') {
          const target = parseFloat(el.dataset.to || el.textContent.replace(/[^\d.]/g, '')) || 0;
          const suffix = el.dataset.suffix || '', prefix = el.dataset.prefix || '', decimals = +(el.dataset.decimals || 0);
          const box = { v: 0 };
          gsap.to(box, { v: target, duration: d * 1.8, delay, ease: 'power3.out',
            onUpdate: () => { el.textContent = prefix + box.v.toFixed(decimals) + suffix; } });
        } else if (kind === 'slide') {
          gsap.from(el, { x: -90 * flipSign, opacity: 0, duration: d, delay, ease: 'power3.out' });
        } else if (kind === 'wipe') {
          gsap.fromTo(el, { clipPath: dir === 'rtl' ? 'inset(0 0 0 100%)' : 'inset(0 100% 0 0)' },
            { clipPath: 'inset(0 0% 0 0%)', duration: d * 1.2, delay, ease: 'power3.inOut' });
        } else if (kind === 'mark') {
          gsap.fromTo(el, { backgroundSize: '0% 100%' }, { backgroundSize: '100% 100%', duration: d * 1.1, delay: delay + 0.3, ease: 'power2.inOut' });
        } else if (kind === 'path') {
          const path = el.closest('.slide').querySelector(el.dataset.path || 'path');
          if (path && root.MotionPathPlugin) gsap.to(el, { motionPath: { path, align: path, alignOrigin: [0.5, 0.5], autoRotate: el.dataset.rotate === '1' },
            duration: d * 3, delay, ease: 'power1.inOut' });
        } else if (FROM[kind]) {
          gsap.from(el, { ...FROM[kind], duration: d, delay, ease: 'power3.out' });
        }
      });
    }

    function transitionName() {
      return (getComputedStyle(doc.documentElement).getPropertyValue('--deck-transition') || 'fade').trim() || 'fade';
    }

    function change(prevIndex, nextIndex) {
      const from = slides[prevIndex], to = slides[nextIndex];
      const keyed = (el) => Array.from(el.querySelectorAll('[data-key]'));
      const shared = core.sharedKeys(keyed(from).map(n => n.dataset.key), keyed(to).map(n => n.dataset.key));
      const forward = nextIndex > prevIndex;
      let flipState = null;
      if (shared.length && root.Flip && Math.abs(nextIndex - prevIndex) === 1) {
        shared.forEach((key) => {
          from.querySelector(`[data-key="${key}"]`).dataset.flipId = key;
          to.querySelector(`[data-key="${key}"]`).dataset.flipId = key;
        });
        flipState = root.Flip.getState(shared.map((key) => from.querySelector(`[data-key="${key}"]`)));
      }
      slides.forEach((el, i) => el.classList.toggle('active', i === nextIndex));
      if (!gsap || reduced) return;
      const t = core.transition(flipState ? 'fade' : transitionName(), forward, dir);
      if (t.duration) {
        from.classList.add('leaving');
        gsap.fromTo(from, { opacity: 1, xPercent: 0, scale: 1 }, { ...t.out, duration: t.duration, ease: 'power3.inOut',
          onComplete: () => { from.classList.remove('leaving'); gsap.set(from, { clearProps: 'all' }); } });
        gsap.fromTo(to, { ...t.in }, { opacity: 1, xPercent: 0, scale: 1, clipPath: 'inset(0 0% 0 0%)', duration: t.duration, ease: 'power3.inOut',
          onComplete: () => gsap.set(to, { clearProps: 'transform,opacity,clipPath' }) });
      }
      if (flipState) {
        root.Flip.from(flipState, { targets: shared.map((key) => to.querySelector(`[data-key="${key}"]`)), duration: 0.9, ease: 'power3.inOut',
          scale: true, absolute: true, simple: true });
      }
    }

    function render(prev) {
      const current = slides[state.slide];
      if (!prev || prev.slide !== state.slide) {
        if (prev) change(prev.slide, state.slide);
        else slides.forEach((el, i) => el.classList.toggle('active', i === state.slide));
        current.querySelectorAll('[data-step]').forEach(n => n.classList.toggle('step-hidden', +n.dataset.step > state.step));
        animate(Array.from(current.querySelectorAll('[data-anim]')).filter(n => !n.closest('[data-step]')));
      } else {
        current.querySelectorAll('[data-step]').forEach(n => n.classList.toggle('step-hidden', +n.dataset.step > state.step));
        if (state.step > prev.step) {
          const revealed = Array.from(current.querySelectorAll(`[data-step="${state.step}"]`));
          const targets = revealed.flatMap(n => n.dataset.anim ? [n] : Array.from(n.querySelectorAll('[data-anim]')));
          if (targets.length) animate(targets);
          else if (gsap && !reduced) gsap.from(revealed, { y: 30, opacity: 0, duration: 0.6, ease: 'power3.out' });
        }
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
