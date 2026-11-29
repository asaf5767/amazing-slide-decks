const test = require('node:test');
const assert = require('node:assert');
const { fromEvents, reduce, initial, replay, MAX_IDEAS } = require('../../ui/theater/state.js');

const RUNNING = { state: 'running', mode: 'plan' };
let seq = 0;
const ev = (type, fields = {}) => ({ seq: ++seq, t: new Date(1e12 + seq * 1000).toISOString(), type, ...fields });
const ideas = (n) => Array.from({ length: n }, (_, k) => ev('idea', { text: 'רעיון ' + k }));
const OUTLINE = ev('outline', { slides: [1, 2, 3, 4].map((i) => ({ i, headline: 'כותרת ' + i })) });
const DIRS = ev('directions', { a: { look: 'ink-paper', preview: 'out/directions/a.html' }, b: { look: 'night-signal', preview: 'x' }, c: { look: 'poster-grid', preview: 'y' } });
const LOG_UNTIL_SLIDE_3 = [ev('material', { items: 3 }), ...ideas(5), OUTLINE, DIRS,
  ev('slide_started', { i: 1 }), ev('slide_written', { i: 1, path: 'slides/01.html' }), ev('slide_checked', { i: 1, issues: [] }),
  ev('slide_started', { i: 2 }), ev('slide_written', { i: 2, path: 'slides/02.html' }), ev('slide_checked', { i: 2, issues: ['גלישה'] }),
  ev('slide_fixed', { i: 2 }), ev('slide_started', { i: 3 })];

test('no event, no progress', () => {
  const s = fromEvents([], RUNNING);
  assert.deepEqual(s.slides, []);
  assert.equal(s.phase, 'waiting');
  assert.equal(s.ideaCount, 0);
});

test('rebuild after reload', () => {               // Review Focus 2
  const s = fromEvents(LOG_UNTIL_SLIDE_3, { state: 'running', mode: 'build' });
  assert.equal(s.phase, 'build');
  assert.equal(s.activeSlide, 3);
  assert.deepEqual(s.slides.map((x) => x.status), ['clean', 'fixed', 'writing', 'waiting']);
});

test('failed run stops ambience', () => {          // Review Focus 3
  const s = fromEvents(LOG_UNTIL_SLIDE_3.slice(0, 9), { state: 'failed', mode: 'build' });
  assert.equal(s.phase, 'stopped');
  assert.equal(s.ambient, false);
});

test('failed event stops even while job record says running', () => {
  const s = fromEvents([...LOG_UNTIL_SLIDE_3, ev('failed', { reason: 'x' })], { state: 'running', mode: 'build' });
  assert.equal(s.phase, 'stopped');
  assert.equal(s.reason, 'x');
});

test('idea wall capped', () => {                     // Review Focus 4
  const s = fromEvents(ideas(500), RUNNING);
  assert.equal(s.ideas.length, MAX_IDEAS);
  assert.equal(s.ideaCount, 500);
});

test('issues then fixed', () => {
  let s = initial();
  s = reduce(s, OUTLINE);
  s = reduce(s, ev('slide_started', { i: 1 }));
  s = reduce(s, ev('slide_checked', { i: 1, issues: ['a'] }));
  assert.equal(s.slides[0].status, 'issues');
  assert.deepEqual(s.slides[0].issues, ['a']);
  s = reduce(s, ev('slide_fixed', { i: 1 }));
  assert.equal(s.slides[0].status, 'fixed');
});

test('directions wait for a pick once planning ends', () => {
  const s = fromEvents([OUTLINE, DIRS], { state: 'done', mode: 'plan' });
  assert.equal(s.phase, 'pick');
  assert.equal(s.directions.b.look, 'night-signal');
});

test('build starting after pick leaves pick phase', () => {
  const s = fromEvents([OUTLINE, DIRS], { state: 'running', mode: 'build' });
  assert.equal(s.phase, 'build');
  assert.equal(s.activeSlide, null);
});

test('done', () => {
  const s = fromEvents([...LOG_UNTIL_SLIDE_3, ev('done')], { state: 'done', mode: 'build' });
  assert.equal(s.phase, 'done');
  assert.equal(s.ambient, false);
});

test('replay plays every event in order, faster, gaps clamped', () => {
  const delays = []; const seen = [];
  const schedule = (fn, ms) => { delays.push(ms); fn(); return 0; };
  replay(LOG_UNTIL_SLIDE_3, 8, (state, event) => seen.push(event.seq), schedule);
  assert.deepEqual(seen, LOG_UNTIL_SLIDE_3.map((e) => e.seq));
  assert.ok(delays.every((d) => d >= 50 / 8 && d <= 1500 / 8));
});
