/* Editor: slide rail (drag to reorder, delete), the live slide with in-place text editing,
   look switcher, speaker notes and "ask Claude" for the current slide. */
(function (root) {
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  function mount(app, id, ctx) {
    const { api, t, toast } = ctx;
    let data = null, current = 1, looks = [], saveTimer = null;
    app.innerHTML = `
      <section class="editor">
        <div class="th-head"><h1 class="th-title" id="ed-title"></h1>
          <div class="th-actions" id="ed-actions"></div></div>
        <p class="ed-hint">${esc(t('ed.hint'))}</p>
        <div class="ed-grid">
          <ol class="ed-rail" id="ed-rail"></ol>
          <div class="ed-main"><div class="frame ed-frame" id="ed-frame"><iframe id="ed-iframe"></iframe></div><span class="ed-status" id="ed-status"></span></div>
          <aside class="ed-side">
            <div class="group"><div class="label">${esc(t('ed.look'))}</div><div class="ed-looks" id="ed-looks"></div></div>
            <div class="group"><label for="ed-notes">${esc(t('ed.notes'))}</label><textarea class="field ed-notes" id="ed-notes" rows="5"></textarea></div>
            <div class="group"><label for="ed-ask">${esc(t('ed.ask'))}</label><textarea class="field" id="ed-ask" rows="3" placeholder="${esc(t('ed.ask.placeholder'))}"></textarea>
              <button class="btn" id="ed-ask-go" type="button" style="margin-top:12px">${esc(t('ed.ask.go'))}</button></div>
          </aside>
        </div>
      </section>`;
    const $ = (sel) => app.querySelector(sel);
    const frame = $('#ed-frame'), iframe = $('#ed-iframe');

    function status(key) { $('#ed-status').textContent = key ? t(key) : ''; }
    function scale() { iframe.style.transform = `scale(${frame.clientWidth / 1920})`; }
    function load(i) {
      current = i;
      iframe.onload = () => { frame.classList.add('has-iframe'); scale(); };
      iframe.src = `/present/${id}?edit=1&slide=${i}&v=${Date.now()}`;
      const s = data.slides[i - 1];
      $('#ed-notes').value = s ? s.notes : '';
      app.querySelectorAll('.ed-rail li').forEach((li) => li.classList.toggle('on', +li.dataset.i === i));
    }

    function rail() {
      const box = $('#ed-rail');
      box.innerHTML = data.slides.map((s) => `
        <li draggable="true" data-i="${s.i}" data-id="${esc(s.id)}"><div class="frame"><iframe tabindex="-1" loading="lazy" src="/present/${id}?static=1&slide=${s.i}&v=${Date.now()}"></iframe></div>
          <span class="no">${String(s.i).padStart(2, '0')}</span><button class="ed-del" type="button" title="×">×</button></li>`).join('');
      box.querySelectorAll('li').forEach((li) => {
        const f = li.querySelector('.frame'), ifr = li.querySelector('iframe');
        ifr.onload = () => { f.classList.add('has-iframe'); ifr.style.transform = `scale(${f.clientWidth / 1920})`; };
        li.addEventListener('click', (e) => { if (!e.target.closest('.ed-del')) load(+li.dataset.i); });
        li.querySelector('.ed-del').addEventListener('click', async () => {
          if (!confirm(t('ed.delete'))) return;
          try { await api('POST', '/api/delete-slide', { project: id, i: +li.dataset.i }); await refresh(Math.max(1, Math.min(current, data.slides.length - 1))); }
          catch (err) { toast(err.message); }
        });
        li.addEventListener('dragstart', (e) => { li.classList.add('dragging'); e.dataTransfer.effectAllowed = 'move'; });
        li.addEventListener('dragend', async () => {
          li.classList.remove('dragging');
          const order = Array.from(box.querySelectorAll('li')).map((x) => x.dataset.id);
          if (order.join() === data.slides.map((s) => s.id).join()) return;
          try { await api('POST', '/api/reorder', { project: id, order }); await refresh(1 + order.indexOf(li.dataset.id)); }
          catch (err) { toast(err.message); }
        });
      });
      box.addEventListener('dragover', (e) => {
        e.preventDefault();
        const dragging = box.querySelector('.dragging');
        const after = Array.from(box.querySelectorAll('li:not(.dragging)')).find((x) => e.clientY < x.getBoundingClientRect().top + x.offsetHeight / 2);
        if (dragging) box.insertBefore(dragging, after || null);
      });
    }

    function lookSwitcher() {
      $('#ed-looks').innerHTML = looks.map((l) => `<button type="button" class="ed-look" data-look="${esc(l.slug)}" aria-pressed="${l.slug === data.deck.look}"
        style="--bg:${esc(l.palette.bg)};--ink:${esc(l.palette.ink)};--ac:${esc(l.palette.accent)}"><span class="sw"></span>${esc(l.name_he && document.documentElement.lang === 'he' ? l.name_he : l.name_en)}</button>`).join('');
      app.querySelectorAll('.ed-look').forEach((b) => b.addEventListener('click', async () => {
        try { await api('POST', '/api/look', { project: id, look: b.dataset.look }); await refresh(current); }
        catch (err) { toast(err.message); }
      }));
    }

    function actions() {
      $('#ed-actions').innerHTML = `
        <a class="btn ghost" href="#/deck/${id}">${esc(t('ed.back'))}</a>
        <a class="btn ghost" href="/api/export?id=${id}&format=pdf" data-export>${esc(t('ed.pdf'))}</a>
        <a class="btn ghost" href="/api/export?id=${id}&format=pptx" data-export>${esc(t('ed.pptx'))}</a>
        <a class="btn ghost" href="/present/${id}?presenter=1" target="deck-presenter">${esc(t('ed.presenter'))}</a>
        <a class="btn" href="/present/${id}" target="_blank">▶ ${esc(t('deck.present'))}</a>`;
      app.querySelectorAll('[data-export]').forEach((a) => a.addEventListener('click', () => status('ed.exporting')));
    }

    async function refresh(focus) {
      data = await api('GET', `/api/slides?id=${id}`);
      $('#ed-title').textContent = data.deck.title;
      $('#ed-title').dir = data.deck.dir;
      rail(); lookSwitcher(); load(Math.min(focus || current, data.slides.length));
    }

    function onMessage(e) {
      const d = e.data || {};
      if (d.type !== 'deck-edit' || e.source !== iframe.contentWindow) return;
      status('ed.saving');
      api('POST', '/api/slide-text', { project: id, i: d.slide, edits: [{ n: d.n, html: d.html }] })
        .then(() => { status('ed.saved'); const thumb = app.querySelector(`.ed-rail li[data-i="${d.slide}"] iframe`); if (thumb) thumb.src = `/present/${id}?static=1&slide=${d.slide}&v=${Date.now()}`; })
        .catch((err) => toast(err.message));
    }
    root.addEventListener('message', onMessage);
    $('#ed-notes').addEventListener('input', () => {
      clearTimeout(saveTimer); status('ed.saving');
      saveTimer = setTimeout(() => api('POST', '/api/notes', { project: id, i: current, notes: $('#ed-notes').value })
        .then(() => { status('ed.saved'); data.slides[current - 1].notes = $('#ed-notes').value; }).catch((err) => toast(err.message)), 700);
    });
    $('#ed-ask-go').addEventListener('click', async () => {
      const note = $('#ed-ask').value.trim();
      if (!note) return;
      try { await api('POST', '/api/ask', { project: id, notes: [{ i: current, note }] }); location.hash = '#/deck/' + id; }
      catch (err) { toast(err.message); }
    });
    const onResize = () => { scale(); app.querySelectorAll('.ed-rail .frame').forEach((f) => { const i = f.querySelector('iframe'); if (i) i.style.transform = `scale(${f.clientWidth / 1920})`; }); };
    root.addEventListener('resize', onResize);
    actions();
    Promise.all([api('GET', '/api/looks'), refresh(1)]).then(([l]) => { looks = l; lookSwitcher(); }).catch((err) => toast(err.message));
    return () => { root.removeEventListener('message', onMessage); root.removeEventListener('resize', onResize); };
  }

  root.DeckEditor = { mount };
})(window);
