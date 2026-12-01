/* Build Theater view. Polls /api/events and animates each new event; on load it draws the
   current state instantly (a reload never replays fake progress). Replay re-runs the stored
   log at 8x for screen recording. */
(function (root) {
  const S = root.TheaterState;
  const POLL_MS = 1200;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const gsap = root.gsap;

  function mount(app, id, ctx) {
    const { api, t, toast } = ctx;
    let deck = null, job = null, events = [], state = S.initial(), timer = null, alive = true, cancelReplay = null, replaying = false, picked = null;
    app.innerHTML = `
      <section class="theater" id="theater">
        <div class="th-head">
          <h1 class="th-title" id="th-title"></h1>
          <div class="th-actions">
            <span class="pill"><span class="dot"></span><span id="th-status"></span></span>
            <button class="btn ghost" id="th-replay" type="button" hidden>⟲ ${esc(t('deck.replay'))}</button>
            <button class="btn ghost" id="th-stop" type="button" hidden>${esc(t('deck.stop'))}</button>
            <a class="btn ghost" id="th-edit" hidden>${esc(t('deck.edit-export'))}</a>
            <a class="btn ghost" id="th-presenter" target="deck-presenter" hidden>${esc(t('ed.presenter'))}</a>
            <a class="btn" id="th-present" target="_blank" hidden>▶ ${esc(t('deck.present'))}</a>
          </div>
        </div>
        <p class="th-recording" id="th-recording" hidden>${esc(t('demo.recording'))}</p>
        <nav class="th-openings" id="th-openings" aria-label="${esc(t('deck.openings'))}" hidden></nav>
        <div class="th-stage" id="th-stage">
          <div class="th-counter" id="th-counter"></div>
          <div class="th-ideas-wrap"><div class="ideas" id="th-ideas"></div></div>
          <div class="slides-grid" id="th-slides"></div>
          <div class="directions" id="th-directions"></div>
          <div class="stopped-note" id="th-stopped" hidden></div>
        </div>
      </section>`;
    const $ = (sel) => app.querySelector(sel);
    const theater = $('#theater');

    function frameScale(frame) {
      const iframe = frame.querySelector('iframe');
      if (iframe) iframe.style.transform = `scale(${frame.clientWidth / 1920})`;
    }
    const onResize = () => app.querySelectorAll('.frame').forEach(frameScale);
    root.addEventListener('resize', onResize);

    function wire() { return '<div class="wire"><i></i><i></i><i></i></div>'; }

    function iframeInto(frame, src, animate) {
      let iframe = frame.querySelector('iframe');
      if (!iframe) { iframe = document.createElement('iframe'); iframe.setAttribute('tabindex', '-1'); iframe.setAttribute('loading', 'lazy'); frame.appendChild(iframe); }
      iframe.onload = () => {
        frame.classList.add('has-iframe'); frameScale(frame);
        if (animate && gsap) gsap.fromTo(iframe, { opacity: 0, filter: 'blur(12px)' }, { opacity: 1, filter: 'blur(0px)', duration: .7, ease: 'power2.out' });
      };
      iframe.src = src;
    }

    function statusText(s) {
      const total = s.slides.length;
      switch (s.phase) {
        case 'waiting': return t('stage.waiting');
        case 'ideas': return t('stage.ideas');
        case 'outline': return t('stage.outline');
        case 'directions': return t('stage.directions');
        case 'pick': return t('stage.pick');
        case 'build': {
          const active = s.slides.find((x) => x.i === s.activeSlide);
          if (!active) return t('stage.build');
          const verb = active.status === 'issues' ? 'stage.fix' : active.status === 'written' ? 'stage.check' : 'stage.build';
          return `${t(verb)} ${active.i} / ${total}`;
        }
        case 'done': return t('stage.done');
        default: return t('stage.stopped');
      }
    }

    function counter(s, animate) {
      const box = $('#th-counter');
      const slides = s.slides.length;
      const html = `<span><b data-n="${s.ideaCount}">${s.ideaCount}</b>${esc(t('count.ideas'))}</span>` +
        (slides ? `<span class="arrow">←</span><span><b>${slides}</b>${esc(t('count.slides'))}</span>` : '');
      const prev = box.querySelector('b[data-n]');
      const from = prev ? +prev.dataset.n : 0;
      box.innerHTML = html;
      if (animate && gsap && s.ideaCount > from) {
        const b = box.querySelector('b[data-n]'); const o = { v: from };
        gsap.to(o, { v: s.ideaCount, duration: .6, ease: 'power2.out', onUpdate: () => { b.textContent = Math.round(o.v); } });
      }
    }

    function ideas(s, animate) {
      const box = $('#th-ideas');
      const have = box.children.length;
      const fresh = [];
      for (let k = have; k < s.ideas.length; k++) {
        const el = document.createElement('div');
        el.className = 'idea'; el.textContent = s.ideas[k]; el.dir = 'auto';
        el.style.rotate = ((k * 37) % 7 - 3) + 'deg';
        box.appendChild(el); fresh.push(el);
      }
      if (animate && gsap && fresh.length) gsap.from(fresh, { scale: .4, opacity: 0, y: 30, duration: .5, stagger: .06, ease: 'back.out(1.6)' });
    }

    function slides(s, animate, event) {
      const box = $('#th-slides');
      const flying = event && event.type === 'outline' && animate ? Array.from(app.querySelectorAll('.idea')) : [];
      const ideaRects = flying.map((el) => el.getBoundingClientRect());
      s.slides.forEach((slide) => {
        let frame = box.querySelector(`[data-i="${slide.i}"]`);
        const created = !frame;
        if (!frame) {
          frame = document.createElement('div');
          frame.className = 'frame'; frame.dataset.i = slide.i;
          frame.innerHTML = `${wire()}<span class="no">${String(slide.i).padStart(2, '0')}</span><div class="headline" dir="auto">${esc(slide.headline)}</div><div class="scan"></div><span class="badge"></span><div class="issue-list"></div>`;
          box.appendChild(frame);
        }
        const status = slide.status;
        ['writing', 'written', 'checking', 'issues', 'fixed', 'clean', 'waiting'].forEach((c) => frame.classList.toggle(c, c === status));
        frame.querySelector('.badge').textContent = status === 'issues' ? '!' : (status === 'fixed' || status === 'clean') ? '✓' : '';
        frame.querySelector('.issue-list').innerHTML = (slide.issues || []).slice(0, 3).map((x) => `<span dir="auto">${esc(x)}</span>`).join('');
        const touched = event && event.i === slide.i;
        if (slide.path && (!frame.querySelector('iframe') || (touched && ['slide_fixed', 'slide_written'].includes(event.type)))) {
          iframeInto(frame, `/present/${id}?static=1&slide=${slide.i}&v=${event ? event.seq : 0}`, animate);
        }
        if (touched && animate && gsap) {
          if (event.type === 'slide_written') {
            frame.classList.add('checking');
            gsap.fromTo(frame.querySelector('.scan'), { xPercent: document.dir === 'rtl' ? 600 : -120 }, { xPercent: document.dir === 'rtl' ? -120 : 600, duration: 1.4, repeat: 1, ease: 'none',
              onComplete: () => frame.classList.remove('checking') });
          }
          if (event.type === 'slide_checked' || event.type === 'slide_fixed') gsap.from(frame.querySelector('.badge'), { scale: 0, duration: .45, ease: 'back.out(2.5)' });
          if (event.type === 'slide_started') gsap.fromTo(frame, { scale: .96 }, { scale: 1, duration: .5, ease: 'power3.out' });
        }
        if (created && animate && gsap && event && event.type === 'outline') {
          gsap.from(frame, { opacity: 0, y: 40, scale: .9, duration: .6, delay: .5 + slide.i * .06, ease: 'power3.out' });
        }
      });
      theater.classList.toggle('has-slides', s.slides.length > 0 && !['ideas', 'waiting'].includes(s.phase));
      if (event && event.type === 'done' && animate && gsap) {  // the finished deck takes a bow
        gsap.fromTo(box.children, { scale: 1 }, { scale: 1.04, duration: .25, yoyo: true, repeat: 1, stagger: .05, ease: 'power2.out' });
        gsap.fromTo('#th-present', { scale: .6, opacity: 0 }, { scale: 1, opacity: 1, duration: .6, delay: .4, ease: 'back.out(2)' });
      }
      if (flying.length && gsap) {  // ideas fly into the story columns
        const layer = document.createElement('div');
        layer.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:30';
        document.body.appendChild(layer);
        const frames = Array.from(box.children);
        flying.forEach((el, k) => {
          const r = ideaRects[k]; const clone = el.cloneNode(true);
          clone.style.cssText += `;position:fixed;margin:0;left:${r.left}px;top:${r.top}px;width:${r.width}px`;
          layer.appendChild(clone);
          const target = frames[k % frames.length].getBoundingClientRect();
          gsap.to(clone, { left: target.left + target.width / 2 - r.width / 2, top: target.top + target.height / 2 - r.height / 2, scale: .25, opacity: 0, rotate: 0,
            duration: 1.1, delay: k * .015, ease: 'power3.inOut', onComplete: () => clone.remove() });
        });
        setTimeout(() => layer.remove(), 2600);
      }
      onResize();
    }

    function directions(s, animate, event) {
      const box = $('#th-directions');
      const openings = $('#th-openings');
      openings.hidden = s.phase !== 'done' || !s.directions;
      if (!openings.hidden && !openings.childElementCount) {
        openings.innerHTML = `<strong>${esc(t('deck.openings'))}</strong>` + ['a', 'b', 'c'].map((k) =>
          `<a class="btn ghost" target="_blank" rel="noopener" href="/deck-files/${id}/out/directions/${k}.html"><bdi>${k.toUpperCase()} · ${esc(s.directions[k].look)}</bdi> ↗</a>`).join('');
      }
      if (!s.directions || !['directions', 'pick'].includes(s.phase)) return;
      const built = `${s.directions.a.preview}:${replaying}`;
      if (box.dataset.built === built) return;
      box.dataset.built = built;
      box.innerHTML = `<h2>${esc(t(replaying ? 'deck.openings' : 'deck.pick'))}</h2><p>${esc(t(replaying ? 'deck.recorded' : 'deck.pick.sub'))}</p>
        <div class="dir-row">${['a', 'b', 'c'].map((k) => `<div class="dir" data-k="${k}"><div class="frame">${wire()}</div><span class="look-name">${esc((s.directions[k] || {}).look || '')}</span></div>`).join('')}</div>
        <div class="pick-bar"><input class="field" id="th-note" maxlength="300" placeholder="${esc(t('deck.pick.note'))}"><button class="btn" id="th-pick" type="button" disabled>${esc(t('deck.pick.go'))}</button></div>`;
      box.querySelectorAll('.dir').forEach((dir) => {
        const k = dir.dataset.k; const frame = dir.querySelector('.frame');
        iframeInto(frame, `/deck-files/${id}/${(s.directions[k] || {}).preview}`, animate);
        if (replaying) return;
        frame.addEventListener('click', () => {
          picked = k;
          box.querySelectorAll('.dir').forEach((d) => d.classList.toggle('selected', d === dir));
          $('#th-pick').disabled = state.phase !== 'pick';
        });
      });
      if (replaying) { box.querySelector('.pick-bar').remove(); return; }
      $('#th-pick').addEventListener('click', async () => {
        if (!picked) return;
        $('#th-pick').disabled = true;
        try {
          const res = await api('POST', '/api/direction', { project: id, pick: picked, note: $('#th-note').value });
          job = { job: res.job, state: 'running', mode: 'build' };
          paint(null, false);
        } catch (err) { toast(err.message); $('#th-pick').disabled = false; }
      });
      if (animate && gsap) gsap.from(box.querySelectorAll('.dir'), { y: 60, opacity: 0, rotate: (k) => [-3, 0, 3][k], duration: .8, stagger: .15, ease: 'power3.out' });
    }

    function chrome(s) {
      theater.className = `theater phase-${s.phase}${s.ambient ? ' ambient' : ''}${s.slides.length && !['ideas', 'waiting'].includes(s.phase) ? ' has-slides' : ''}`;
      $('#th-status').textContent = (replaying ? t('deck.recorded') + ' · ' : '') + statusText(s);
      $('#th-recording').hidden = deck.example !== 'lightning-thunder';
      const present = $('#th-present');
      present.hidden = s.phase !== 'done';
      present.href = `/present/${id}`;
      $('#th-edit').hidden = s.phase !== 'done';
      $('#th-edit').href = `#/edit/${id}`;
      $('#th-presenter').hidden = s.phase !== 'done';
      $('#th-presenter').href = `/present/${id}?presenter=1`;
      $('#th-replay').hidden = !events.length || (job && job.state === 'running');
      $('#th-replay').disabled = replaying;
      $('#th-stop').hidden = !(job && job.state === 'running');
      const stopped = $('#th-stopped');
      stopped.hidden = s.phase !== 'stopped';
      const reason = s.reason === 'claude.login-required' ? t('err.claude.login-required') :
        (s.reason && !s.reason.includes('.') ? s.reason : t('stage.stopped'));
      stopped.textContent = stopped.hidden ? '' : reason;
      const pick = $('#th-pick');
      if (pick) pick.disabled = !(picked && s.phase === 'pick');
    }

    function paint(event, animate, s = event ? state : S.settle(state, job)) {
      counter(s, animate); ideas(s, animate); slides(s, animate, event); directions(s, animate, event); chrome(s);
    }

    async function poll() {
      if (!alive) return;
      try {
        if (replaying) return;
        const res = await api('GET', `/api/events?project=${id}&after=${state.lastSeq}`);
        if (!alive || replaying) return;
        const first = !events.length && !deck.__painted;
        job = res.job;
        for (const e of res.events) {
          events.push(e);
          state = S.reduce(state, e);
          if (!first) paint(e, true);
        }
        state = S.settle(state, job);
        deck.__painted = true;
        paint(null, false);
      } catch (err) { /* server restarting: try again next tick */ }
      finally { if (alive) timer = setTimeout(poll, POLL_MS); }
    }

    $('#th-replay').addEventListener('click', () => {
      if (replaying || !events.length) return;
      replaying = true;
      $('#th-ideas').replaceChildren(); $('#th-slides').replaceChildren(); $('#th-directions').replaceChildren(); delete $('#th-directions').dataset.built;
      const last = events[events.length - 1];
      cancelReplay = S.replay(events, deck.example ? 1 : 8, (s, e) => {
        paint(e, true, s);
        if (e === last) { replaying = false; paint(null, false); }
      });
    });
    $('#th-stop').addEventListener('click', async () => { if (job) { try { job = await api('POST', '/api/cancel', { job: job.job }); } catch (e) {} } });

    (async () => {
      try {
        const res = await api('GET', `/api/deck?id=${id}`);
        deck = res.deck; job = res.job;
        $('#th-title').textContent = deck.title;
        $('#th-title').dir = deck.dir;
        if (gsap) gsap.from('.th-head', { y: -20, opacity: 0, duration: .6, ease: 'power3.out' });
        poll();
      } catch (err) { toast(err.message); }
    })();

    return () => { alive = false; clearTimeout(timer); if (cancelReplay) cancelReplay(); root.removeEventListener('resize', onResize); };
  }

  root.DeckTheater = { mount };
})(window);
