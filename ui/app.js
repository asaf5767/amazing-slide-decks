/* Studio shell: home, new deck form, deck view (the Build Theater). Hash routes:
   #/  ·  #/new  ·  #/deck/<id> */
(function () {
  const t = (k) => I18n.t(k);
  const app = document.getElementById('app');
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  let teardown = null;

  async function api(method, path, body) {
    const res = await fetch(path, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw Object.assign(new Error(data.error || 'error'), { status: res.status, data });
    return data;
  }
  window.DeckApi = api;

  function toast(key) {
    const el = document.createElement('div');
    el.className = 'toast';
    const name = key.startsWith('err.') ? key : 'err.' + key;
    el.textContent = I18n.t(name) === name ? t('err.generic') : I18n.t(name);
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 6000);
  }
  window.DeckToast = toast;

  function applyLang() {
    document.documentElement.lang = I18n.lang;
    document.documentElement.dir = I18n.lang === 'he' ? 'rtl' : 'ltr';
    document.title = t('app.name');
    document.querySelectorAll('[data-t]').forEach((el) => { el.textContent = t(el.dataset.t); });
    document.getElementById('lang-toggle').textContent = I18n.lang === 'he' ? 'EN' : 'עב';
  }

  async function home() {
    app.innerHTML = `
      <section class="hero">
        <h1>${esc(t('home.title'))}</h1>
        <p>${esc(t('home.sub'))}</p>
        <a class="btn" href="#/new">＋ ${esc(t('home.new'))}</a>
      </section>
      <div class="section-title">${esc(t('home.yours'))}</div>
      <div class="decks" id="decks"></div>`;
    if (window.gsap) gsap.from('.hero > *', { y: 30, opacity: 0, duration: .8, stagger: .1, ease: 'power3.out' });
    const decks = await api('GET', '/api/decks').catch(() => []);
    const box = document.getElementById('decks');
    if (!decks.length) { box.innerHTML = `<div class="empty">${esc(t('home.empty'))}</div>`; return; }
    box.innerHTML = decks.map((d) => `
      <a class="deck-card" href="#/deck/${esc(d.id)}" dir="${d.lang === 'he' ? 'rtl' : 'ltr'}">
        <h3>${esc(d.title)}</h3>
        <div class="meta">${d.slides} ${esc(t('home.slides'))} · ${new Date(d.created * 1000).toLocaleDateString(I18n.lang)}</div>
      </a>`).join('');
  }

  function chips(name, options, selected) {
    return `<div class="chips" data-group="${name}">${options.map(([value, label]) =>
      `<button type="button" class="chip" data-value="${esc(value)}" aria-pressed="${value === selected}">${esc(label)}</button>`).join('')}</div>`;
  }

  function newDeck() {
    const v = { title: '', material: '', lang: I18n.lang, purpose: 'present', length: 10, audience: '', tone: '' };
    app.innerHTML = `
      <section class="new">
        <h1>${esc(t('new.title'))}</h1>
        <textarea class="material" id="material" placeholder="${esc(t('new.material'))}"></textarea>
        <div class="error" id="material-error"></div>
        <div class="group"><div class="label">${esc(t('new.media'))}</div>
          <div class="drops">
            <label class="drop logo-drop"><input type="file" accept="image/*" id="logo-input" hidden><span class="drop-hint">${esc(t('new.logo'))}</span><div class="thumbs" id="logo-thumbs"></div></label>
            <label class="drop"><input type="file" accept="image/*" multiple id="img-input" hidden><span class="drop-hint">${esc(t('new.images'))}</span><div class="thumbs" id="img-thumbs"></div></label>
          </div><div class="error" id="media-error"></div></div>
        <div class="group"><label for="title">${esc(t('new.name'))}</label><input class="field" id="title" maxlength="120"></div>
        <div class="group"><div class="label">${esc(t('new.purpose'))}</div>
          <div class="cards2" data-group="purpose">
            <button type="button" class="pick-card" data-value="present" aria-pressed="true"><strong>${esc(t('new.present'))}</strong><span>${esc(t('new.present.sub'))}</span></button>
            <button type="button" class="pick-card" data-value="read" aria-pressed="false"><strong>${esc(t('new.read'))}</strong><span>${esc(t('new.read.sub'))}</span></button>
          </div></div>
        <div class="group"><div class="label">${esc(t('new.length'))}</div>${chips('length', [5, 8, 10, 12, 15, 20].map((n) => [n, String(n)]), 10)}</div>
        <div class="group"><div class="label">${esc(t('new.audience'))}</div>
          ${chips('audience', ['management', 'team', 'clients', 'students', 'conference'].map((k) => [t('aud.' + k), t('aud.' + k)]), '')}
          <input class="field" id="audience" style="margin-top:12px" placeholder="${esc(t('new.audience.other'))}" maxlength="150"></div>
        <div class="group"><div class="label">${esc(t('new.tone'))}</div>
          ${chips('tone', ['serious', 'inspiring', 'warm', 'bold', 'funny'].map((k) => [t('tone.' + k), t('tone.' + k)]), '')}</div>
        <div class="group"><div class="label">${esc(t('new.lang'))}</div>${chips('lang', [['he', 'עברית'], ['en', 'English']], v.lang)}</div>
        <div class="actions"><button class="btn" id="go" type="button">${esc(t('new.go'))} ←</button><a class="btn ghost" href="#/">${esc(t('new.back'))}</a></div>
      </section>`;
    app.querySelectorAll('[data-group]').forEach((group) => {
      group.addEventListener('click', (e) => {
        const button = e.target.closest('[data-value]');
        if (!button) return;
        const name = group.dataset.group;
        const multiFree = name === 'audience' || name === 'tone';
        const already = button.getAttribute('aria-pressed') === 'true';
        group.querySelectorAll('[data-value]').forEach((b) => b.setAttribute('aria-pressed', 'false'));
        if (!(multiFree && already)) button.setAttribute('aria-pressed', 'true');
        const value = button.dataset.value;
        v[name] = name === 'length' ? +value : (multiFree && already ? '' : value);
        if (name === 'audience') document.getElementById('audience').value = '';
      });
    });
    const uploads = [];
    function readFiles(files, role) {
      Array.from(files).forEach((file) => {
        if (file.size > 8 * 1024 * 1024) { document.getElementById('media-error').textContent = t('new.too-big'); return; }
        const reader = new FileReader();
        reader.onload = () => {
          if (role === 'logo') { for (let k = uploads.length - 1; k >= 0; k--) if (uploads[k].role === 'logo') uploads.splice(k, 1); }
          uploads.push({ name: file.name, data: reader.result, role });
          const box = document.getElementById(role === 'logo' ? 'logo-thumbs' : 'img-thumbs');
          if (role === 'logo') box.innerHTML = '';
          const img = document.createElement('img'); img.src = reader.result; img.alt = '';
          box.appendChild(img);
          if (window.gsap) gsap.from(img, { scale: .5, opacity: 0, duration: .4, ease: 'back.out(2)' });
        };
        reader.readAsDataURL(file);
      });
    }
    document.getElementById('logo-input').addEventListener('change', (e) => readFiles(e.target.files, 'logo'));
    document.getElementById('img-input').addEventListener('change', (e) => readFiles(e.target.files, null));
    app.querySelectorAll('.drop').forEach((drop) => {
      drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('over'); });
      drop.addEventListener('dragleave', () => drop.classList.remove('over'));
      drop.addEventListener('drop', (e) => { e.preventDefault(); drop.classList.remove('over'); readFiles(e.dataTransfer.files, drop.classList.contains('logo-drop') ? 'logo' : null); });
    });
    document.getElementById('go').addEventListener('click', async () => {
      v.material = document.getElementById('material').value;
      v.title = document.getElementById('title').value;
      const typed = document.getElementById('audience').value.trim();
      if (typed) v.audience = typed;
      const errors = DeckForm.validateNew(v);
      document.getElementById('material-error').textContent = errors.material ? t(errors.material) : '';
      if (Object.keys(errors).length) return;
      const button = document.getElementById('go');
      button.disabled = true;
      try {
        const res = await api('POST', '/api/new-deck', { ...DeckForm.toRequest(v), media: uploads });
        location.hash = '#/deck/' + res.id;
      } catch (err) { toast(err.message); button.disabled = false; }
    });
    if (window.gsap) gsap.from('.new > *', { y: 24, opacity: 0, duration: .6, stagger: .05, ease: 'power3.out' });
    document.getElementById('material').focus();
  }

  function deckView(id) {
    teardown = DeckTheater.mount(app, id, { api, t, toast });
  }

  function route() {
    if (teardown) { teardown(); teardown = null; }
    const hash = location.hash || '#/';
    const deck = hash.match(/^#\/deck\/([0-9a-f]{12})$/);
    const edit = hash.match(/^#\/edit\/([0-9a-f]{12})$/);
    window.scrollTo(0, 0);
    if (hash === '#/new') newDeck();
    else if (deck) deckView(deck[1]);
    else if (edit) teardown = DeckEditor.mount(app, edit[1], { api, t, toast });
    else home();
  }

  document.getElementById('lang-toggle').addEventListener('click', () => { I18n.set(I18n.lang === 'he' ? 'en' : 'he'); applyLang(); route(); });
  window.addEventListener('hashchange', route);
  applyLang();
  route();
})();
