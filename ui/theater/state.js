/* Build Theater state: a pure reducer over the build events. The view draws only what this
   state holds, so nothing on screen ever moves without a real event behind it. */
(function (root) {
  const MAX_IDEAS = 80;

  function initial() {
    return { phase: 'waiting', materialItems: 0, ideaCount: 0, ideas: [], slides: [], directions: null,
             activeSlide: null, reason: null, lastSeq: 0, ambient: false };
  }

  function slideAt(slides, i, headline) {
    const index = slides.findIndex((s) => s.i === i);
    if (index >= 0) return [slides, index];
    const added = slides.concat([{ i, headline: headline || '', status: 'waiting', issues: [], path: null }]).sort((a, b) => a.i - b.i);
    return [added, added.findIndex((s) => s.i === i)];
  }

  function updateSlide(state, i, patch) {
    const [slides, index] = slideAt(state.slides, i);
    const next = slides.slice();
    next[index] = { ...next[index], ...patch };
    return next;
  }

  function reduce(state, e) {
    const s = { ...state, lastSeq: Math.max(state.lastSeq, e.seq || 0) };
    switch (e.type) {
      case 'material': return { ...s, phase: 'ideas', materialItems: e.items };
      case 'idea': return { ...s, phase: s.phase === 'waiting' ? 'ideas' : s.phase, ideaCount: s.ideaCount + 1,
        ideas: s.ideas.length < MAX_IDEAS ? s.ideas.concat([e.text]) : s.ideas };
      case 'outline': return { ...s, phase: 'outline',
        slides: (e.slides || []).map((x) => ({ i: x.i, headline: x.headline, status: 'waiting', issues: [], path: null })) };
      case 'directions': return { ...s, phase: 'directions', directions: { a: e.a, b: e.b, c: e.c } };
      case 'slide_started': return { ...s, phase: 'build', activeSlide: e.i, slides: updateSlide(s, e.i, { status: 'writing' }) };
      case 'slide_written': return { ...s, phase: 'build', slides: updateSlide(s, e.i, { status: 'written', path: e.path }) };
      case 'slide_checked': {
        const issues = e.issues || [];
        return { ...s, slides: updateSlide(s, e.i, { status: issues.length ? 'issues' : 'clean', issues }) };
      }
      case 'slide_fixed': return { ...s, slides: updateSlide(s, e.i, { status: 'fixed' }) };
      case 'done': return { ...s, phase: 'done', activeSlide: null };
      case 'failed': return { ...s, phase: 'stopped', reason: e.reason || null };
      default: return s;
    }
  }

  function settle(state, job) {
    let s = state;
    const jobState = job && job.state;
    if (s.phase === 'directions' && job && job.mode === 'plan' && jobState !== 'running') s = { ...s, phase: 'pick' };
    if ((s.phase === 'directions' || s.phase === 'pick') && job && job.mode === 'build') s = { ...s, phase: 'build', activeSlide: null };
    if (['failed', 'stopped'].includes(jobState) && s.phase !== 'done' && s.phase !== 'pick') s = { ...s, phase: 'stopped' };
    const ambient = jobState === 'running' && !['done', 'stopped', 'pick'].includes(s.phase);
    return { ...s, ambient };
  }

  function fromEvents(events, job) {
    return settle(events.reduce(reduce, initial()), job);
  }

  /* Replay a finished build at `speed`x. Gaps follow the real timeline, clamped to 50ms–1.5s
     before speeding up. schedule(fn, ms) defaults to setTimeout; returns a cancel function. */
  function replay(events, speed, onStep, schedule) {
    const wait = schedule || ((fn, ms) => setTimeout(fn, ms));
    let state = initial(); let cancelled = false; let k = 0;
    function step() {
      if (cancelled || k >= events.length) return;
      const e = events[k];
      state = reduce(state, e);
      onStep({ ...state, ambient: true }, e);
      k += 1;
      if (k < events.length) {
        const gap = Date.parse(events[k].t) - Date.parse(e.t);
        const ms = Math.min(1500, Math.max(50, isNaN(gap) ? 300 : gap)) / speed;
        wait(step, ms);
      }
    }
    step();
    return () => { cancelled = true; };
  }

  const api = { initial, reduce, fromEvents, settle, replay, MAX_IDEAS };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.TheaterState = api;
})(typeof window !== 'undefined' ? window : globalThis);
