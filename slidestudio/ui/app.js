(() => {
  'use strict';
  const $ = (id) => document.getElementById(id);
  function h(tag, attrs = {}, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === 'text') node.textContent = v; else node.setAttribute(k, v);
    }
    for (const kid of kids) if (kid !== '' && kid != null) node.append(kid);
    return node;
  }
  let project = null, chosen = [], current = 0;

  async function api(path, body) {
    const init = body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
    let res;
    try { res = await fetch(path, init); } catch { throw new Error('הסטודיו לא עונה. בדקו שהחלון שבו הוא רץ עדיין פתוח.'); }
    const data = await res.json().catch(() => ({ error: 'תשובה לא צפויה מהסטודיו' }));
    if (!res.ok) throw new Error(data.error || 'משהו השתבש');
    return data;
  }

  function show(name) {
    for (const id of ['start', 'board', 'deck']) $(id).hidden = id !== name;
    const steps = [['start', 'חומרים'], ['board', 'לוח סיפור'], ['deck', 'מצגת']];
    $('crumbs').replaceChildren(...steps.map(([id, label]) => h('span', { class: id === name ? 'on' : null, 'aria-current': id === name ? 'step' : null, text: label })));
    document.title = { start: 'Slide Studio', board: 'לוח סיפור · Slide Studio', deck: 'מצגת · Slide Studio' }[name];
  }

  async function route() {
    const m = location.hash.match(/^#\/p\/([0-9a-f]{12})$/);
    if (!m) return show('start');
    try { project = await api(`/api/projects/${m[1]}`); } catch { location.hash = '#/'; return; }
    if (project.deck) renderDeck(); else renderBoard();
  }
  window.addEventListener('hashchange', route);

  // ---- 1. Drop materials -----------------------------------------------------------
  const pick = $('pick'), drop = $('drop');
  function addFiles(list) {
    for (const f of list) if (!chosen.some((x) => x.name === f.name && x.size === f.size)) chosen.push(f);
    drawChosen();
  }
  function drawChosen() {
    $('chosen').replaceChildren(...chosen.map((f, n) => h('li', {}, h('bdi', { dir: 'ltr', text: f.name }),
      h('button', { type: 'button', 'data-n': String(n), 'aria-label': `הסרת ${f.name}`, text: '×' }))));
    $('go').disabled = !chosen.length;
  }
  $('chosen').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-n]');
    if (b) { chosen.splice(Number(b.dataset.n), 1); drawChosen(); }
  });
  pick.addEventListener('change', () => { addFiles(pick.files); pick.value = ''; });
  drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('over'); });
  drop.addEventListener('dragleave', () => drop.classList.remove('over'));
  drop.addEventListener('drop', (e) => { e.preventDefault(); drop.classList.remove('over'); addFiles(e.dataTransfer.files); });
  const base64 = (file) => new Promise((ok, fail) => {
    const r = new FileReader();
    r.onload = () => ok(String(r.result).split(',')[1] || '');
    r.onerror = () => fail(new Error(`לא הצלחתי לקרוא את ${file.name}`));
    r.readAsDataURL(file);
  });
  async function start(useSample) {
    const go = $('go'), sample = $('sample'), err = $('start-error'), busy = useSample ? sample : go, label = busy.textContent;
    err.hidden = true;
    go.disabled = sample.disabled = true;
    busy.textContent = 'קורא את החומרים…';
    try {
      const brief = $('brief').value, author = chosenAuthor();
      const created = useSample ? await api('/api/sample', { brief, author })
        : await api('/api/projects', { brief, author, files: await Promise.all(chosen.map(async (f) => ({ name: f.name, data: await base64(f) }))) });
      chosen = [];
      drawChosen();
      location.hash = `#/p/${created.id}`;
    } catch (e) {
      err.textContent = e.message;
      err.hidden = false;
    } finally {
      busy.textContent = label;
      go.disabled = !chosen.length;
      sample.disabled = false;
    }
  }
  $('go').onclick = () => start(false);
  $('sample').onclick = () => start(true);

  // Who writes the story. Claude is offered only when Claude Code is on this machine.
  const PRIVACY = {
    claude: 'Claude יקרא עותק טקסט של הקבצים ואת התמונות, דרך Claude Code שמחובר אצלכם. שום דבר אחר לא יוצא מהמחשב.',
    rules: 'הקבצים נשמרים רק במחשב הזה ולא נשלחים לשום שירות.',
  };
  const chosenAuthor = () => (document.querySelector('input[name="author"]:checked') || {}).value || 'rules';
  const notePrivacy = () => { $('privacy').textContent = PRIVACY[chosenAuthor()]; };
  document.querySelectorAll('input[name="author"]').forEach((r) => r.addEventListener('change', notePrivacy));
  api('/api/claude').then((info) => {
    if (info.available) return;
    const claude = document.querySelector('input[name="author"][value="claude"]');
    claude.disabled = true;
    document.querySelector('input[name="author"][value="rules"]').checked = true;
    claude.closest('label').querySelector('span').append(h('em', { class: 'hint', text: ` ${info.reason}` }));
    notePrivacy();
  }).catch(() => {});
  notePrivacy();

  // ---- 2. Storyboard ----------------------------------------------------------------
  let polling = 0;
  function renderJob() {
    const job = project.job, running = job && job.state === 'running', failed = job && job.state === 'failed';
    $('job').hidden = !(running || failed);
    $('board-grid').hidden = running || (failed && !project.storyboard);
    document.querySelector('#board .purpose').hidden = running || !project.storyboard;
    if (!job) return;
    $('job-title').textContent = failed ? 'Claude לא סיים את הלוח' : 'Claude כותב את לוח הסיפור';
    const events = job.events.length ? job.events : [{ t: 0, text: 'מכין את החומרים בשביל Claude' }];
    $('job-events').replaceChildren(...events.map((e, n) => h('li', { class: running && n === events.length - 1 ? 'live' : null },
      h('span', { text: e.text }), h('time', { text: `${Math.round(e.t)} ש׳` }))));
    $('job-error').hidden = !failed;
    $('job-error').textContent = job.error || '';
    $('job-cancel').hidden = !running;
    $('job-retry').hidden = $('job-rules').hidden = !failed;
    clearTimeout(polling);
    if (running) polling = setTimeout(async () => {
      try { project = await api(`/api/projects/${project.id}`); } catch { /* keep polling */ }
      if (location.hash.endsWith(project.id)) renderBoard();
    }, 1000);
  }
  $('job-cancel').onclick = async () => { project = await api(`/api/projects/${project.id}/cancel`, {}); renderBoard(); };
  $('job-retry').onclick = async () => { project = await api(`/api/projects/${project.id}/draft`, { author: 'claude' }); renderBoard(); };
  $('job-rules').onclick = async () => { project = await api(`/api/projects/${project.id}/draft`, { author: 'rules' }); renderBoard(); };

  function renderBoard() {
    show('board');
    renderJob();
    if (project.job && project.job.state === 'running') return;
    const board = project.storyboard;
    const err = $('board-error');
    err.hidden = !project.error;
    err.textContent = project.error || '';
    $('approve').hidden = !board;
    document.querySelector('#board .purpose').hidden = !board;
    document.querySelector('#board .preview-panel').classList.toggle('empty', !board);
    if (!board) {
      $('beats').replaceChildren();
      $('flags').replaceChildren();
      $('files').replaceChildren(...project.files.map((f) => h('li', { class: f.status }, h('bdi', { class: 'name', dir: 'ltr', text: f.file }),
        h('span', { class: 'state', text: f.status === 'read' ? 'נקרא' : 'לא נקרא' }))));
      $('preview').removeAttribute('src');
      return;
    }
    $('purpose').value = board.purpose;
    $('purpose-note').replaceChildren(
      { brief: 'מתוך מה שכתבתם.', person: 'עודכן על ידיכם.' }[board.purposeSource] || 'הסקתי את זה מהחומרים. אפשר לתקן כאן.',
      h('br'), h('span', { class: 'author-tag', text: board.author === 'claude' ? 'נכתב על ידי Claude ונבדק מול הקבצים' : 'נכתב לפי כללים קבועים, בלי AI' }));
    $('beats').replaceChildren(...board.beats.map(beatCard));
    $('flags').replaceChildren(...(board.flags.length ? board.flags.map((f) => h('li', {},
      h('span', { class: 'tag', text: f.kind === 'unsupported' ? 'לא נתמך בנתונים' : 'חסר מקור' }), h('span', { class: 'claim', text: f.claim }),
      h('p', { class: 'why', text: f.why }), h('p', { class: 'hint' }, h('bdi', { dir: 'ltr', text: f.file }), `, ${f.where}`)))
      : [h('li', { text: 'כל הטענות בהערות נתמכות בחומרים.' })]));
    $('files').replaceChildren(...board.files.map((f) => h('li', { class: f.status },
      h('bdi', { class: 'name', dir: 'ltr', text: f.file }), h('span', { class: 'state', text: f.summary }),
      f.used ? h('span', { class: 'badge', text: 'בשימוש' }) : '')));
    setSeg();
    loadPreview();
  }
  function beatCard(beat) {
    const input = h('input', { value: beat.headline, maxlength: '140', dir: 'auto', 'aria-label': 'כותרת השקף', 'data-beat': beat.id });
    const saved = h('span', { class: 'saved', role: 'status' });
    input.addEventListener('change', async () => {
      try {
        project = await api(`/api/projects/${project.id}/storyboard`, { beat: beat.id, headline: input.value });
        saved.textContent = 'נשמר';
        if (beat.kind === 'trend') loadPreview();
      } catch (e) { saved.textContent = e.message; }
    });
    const evidence = h('ul', { class: 'evidence', 'aria-label': 'מקורות' }, ...beat.evidence.map((e) => h('li', {},
      h('bdi', { class: 'src', dir: 'ltr', text: e.file }), ' ', h('span', { class: 'where', text: e.where }),
      e.verified === false ? h('span', { class: 'unverified', text: 'לא נמצא בקובץ' }) : '',
      e.verified === null ? h('span', { class: 'seen', text: 'מה ש־Claude ראה בתמונה' }) : '',
      e.quote ? h('q', { text: e.quote }) : '')));
    const warnings = (beat.warnings || []).length ? h('ul', { class: 'warnings' }, ...beat.warnings.map((w) => h('li', { text: w }))) : '';
    return h('li', { class: 'beat', 'data-kind': beat.kind }, input, saved, h('p', { class: 'visual', text: beat.visual }), warnings, evidence);
  }
  $('purpose').addEventListener('change', async () => {
    try {
      project = await api(`/api/projects/${project.id}/storyboard`, { purpose: $('purpose').value });
      $('purpose-note').textContent = 'עודכן על ידיכם.';
    } catch (e) { $('purpose-note').textContent = e.message; }
  });
  function loadPreview() {
    $('preview').src = `/preview/${project.id}?mode=${project.mode}`;
    $('preview-note').textContent = 'זה השקף האמיתי מהמצגת המוצעת, עם המספרים מהגיליון שלכם. "השלב הבא" מראה את מה שהמציג יראה בכל לחיצה.';
  }
  const send = (frame, msg) => frame.contentWindow && frame.contentWindow.postMessage(msg, location.origin);
  $('p-next').onclick = () => send($('preview'), { deck: 'next' });
  $('p-replay').onclick = () => send($('preview'), { deck: 'replay' });
  $('approve').onclick = async () => {
    const b = $('approve'), label = b.textContent;
    b.disabled = true;
    b.textContent = 'בונה את המצגת…';
    try { project = await api(`/api/projects/${project.id}/approve`, {}); current = 0; renderDeck(); }
    catch (e) { $('board-error').textContent = e.message; $('board-error').hidden = false; }
    finally { b.disabled = false; b.textContent = label; }
  };

  // The creative dial: one setting for the deck, saved with the project.
  function setSeg() {
    document.querySelectorAll('.seg button[data-mode]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.mode === project.mode)));
  }
  document.querySelectorAll('.seg button[data-mode]').forEach((b) => b.addEventListener('click', async () => {
    if (b.dataset.mode === project.mode) return;
    project = await api(`/api/projects/${project.id}/mode`, { mode: b.dataset.mode });
    setSeg();
    for (const id of ['preview', 'slide-view']) send($(id), { deck: 'mode', mode: project.mode });
    if (project.deck) drawRail();
  }));

  // ---- 3. Deck: edit one slide, present, download --------------------------------------
  const FIELDS = { title: ['headline', 'sub', 'notes'], trend: ['headline', 'chartTitle', 'question', 'notes'],
    evidence: ['headline', 'body', 'caveat', 'caption', 'notes'], list: ['headline', 'items', 'notes'] };
  const LABELS = { headline: 'כותרת', sub: 'שורת משנה', notes: 'מה לומר (הערות דובר, לא מוצגות לקהל)', chartTitle: 'כותרת הגרף',
    question: 'השאלה על הקפיצה', body: 'טקסט', caveat: 'הסתייגות', caption: 'כיתוב לצילום המסך', items: 'פריטים, שורה לכל פריט' };
  const LONG = new Set(['notes', 'body', 'caveat', 'items']);

  function renderDeck() {
    show('deck');
    $('deck-title').textContent = project.deck.title;
    $('present').href = `/deck/${project.id}`;
    $('download').href = `/deck/${project.id}?download=1`;
    setSeg();
    drawRail();
    select(Math.min(current, project.deck.slides.length - 1));
  }
  function drawRail() {
    $('rail').replaceChildren(...project.deck.slides.map((s, n) => h('li', {},
      h('iframe', { src: `/deck/${project.id}?only=${s.id}&embed=1&static=1&slide=0&mode=${project.mode}&v=${Date.now()}`, tabindex: '-1', 'aria-hidden': 'true', title: `שקף ${n + 1}` }),
      h('button', { type: 'button', class: 'pick', 'data-n': String(n), 'aria-current': String(n === current), 'aria-label': `שקף ${n + 1}: ${s.headline}` },
        h('span', { class: 'num', text: String(n + 1) })))));
  }
  $('rail').addEventListener('click', (e) => { const b = e.target.closest('.pick'); if (b) select(Number(b.dataset.n)); });
  function select(n) {
    current = n;
    const s = project.deck.slides[n];
    $('rail').querySelectorAll('.pick').forEach((b, k) => b.setAttribute('aria-current', String(k === n)));
    $('slide-view').src = `/deck/${project.id}?only=${s.id}&embed=1&mode=${project.mode}&v=${Date.now()}`;
    const form = $('edit');
    form.replaceChildren(h('p', { class: 'hint', text: `שקף ${n + 1} מתוך ${project.deck.slides.length}. השמירה משנה רק את השקף הזה.` }),
      ...FIELDS[s.kind].map((key) => {
        const value = key === 'items' ? (s.items || []).join('\n') : (s[key] || '');
        const input = LONG.has(key) ? h('textarea', { name: key, dir: 'auto' }) : h('input', { name: key, dir: 'auto', value });
        if (LONG.has(key)) input.value = value;
        return h('label', {}, h('span', { text: LABELS[key] }), input);
      }),
      s.focus ? h('label', { class: 'check' }, h('input', { type: 'checkbox', name: 'highlight', checked: s.highlight !== false ? '' : null }),
        h('span', { text: 'להדגיש על צילום המסך את מה שהשתנה' })) : '',
      h('div', { class: 'row' }, h('button', { type: 'submit', class: 'primary', text: 'שמירת השקף' })));
  }
  $('edit').addEventListener('submit', async (e) => {
    e.preventDefault();
    const s = project.deck.slides[current], fields = {};
    for (const el of e.target.elements) {
      if (!el.name) continue;
      fields[el.name] = el.name === 'items' ? el.value.split('\n').map((x) => x.trim()).filter(Boolean)
        : el.type === 'checkbox' ? el.checked : el.value;
    }
    try {
      project = await api(`/api/projects/${project.id}/slide`, { slide: s.id, fields });
      toast('השקף נשמר. שאר השקפים לא השתנו.');
      drawRail();
      select(current);
    } catch (err) { toast(err.message, true); }
  });
  $('s-next').onclick = () => send($('slide-view'), { deck: 'next' });
  $('s-replay').onclick = () => send($('slide-view'), { deck: 'replay' });
  function toast(text, bad) {
    const t = $('toast');
    t.textContent = text;
    t.classList.toggle('bad', Boolean(bad));
  }

  drawChosen();
  route();
})();
