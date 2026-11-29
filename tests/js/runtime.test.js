const test = require('node:test');
const assert = require('node:assert');
const { core } = require('../../deck-runtime/runtime.js');

test('next reveals steps before advancing slide', () => {
  let s = core.start([2, 0]);           // slide 1 has 2 click-steps, slide 2 has none
  s = core.next(s); assert.deepEqual([s.slide, s.step], [0, 1]);
  s = core.next(s); assert.deepEqual([s.slide, s.step], [0, 2]);
  s = core.next(s); assert.deepEqual([s.slide, s.step], [1, 0]);
});

test('next stops at the last slide', () => {
  let s = core.start([0, 0]);
  s = core.next(core.next(core.next(s)));
  assert.deepEqual([s.slide, s.step], [1, 0]);
});

test('prev goes back a step then a slide (landing fully built)', () => {
  let s = core.start([0, 2]);
  s = core.next(s);                     // slide 2, step 0
  s = core.prev(s);                     // back to slide 1
  assert.deepEqual([s.slide, s.step], [0, 0]);
  s = core.goto(s, 1, 'end');
  assert.deepEqual([s.slide, s.step], [1, 2]);
  s = core.prev(s); assert.deepEqual([s.slide, s.step], [1, 1]);
});

test('keys map to actions, RTL flips arrows', () => {
  assert.equal(core.action('ArrowRight', 'ltr'), 'next');
  assert.equal(core.action('ArrowRight', 'rtl'), 'prev');
  assert.equal(core.action('ArrowLeft', 'rtl'), 'next');
  assert.equal(core.action('PageDown', 'rtl'), 'next');
  assert.equal(core.action(' ', 'rtl'), 'next');
  assert.equal(core.action('PageUp', 'ltr'), 'prev');
  assert.equal(core.action('x', 'ltr'), null);
});

test('reduced motion makes entrance durations zero', () => {
  assert.equal(core.duration(0.8, true), 0);
  assert.equal(core.duration(0.8, false), 0.8);
});

test('fit scale letterboxes 16:9', () => {
  const f = core.fit(1000, 1000);
  assert.equal(f.scale, 1000 / 1920);
  assert.equal(f.x, 0);
  assert.ok(f.y > 0);
});

test('transition: push moves along reading direction', () => {
  const ltr = core.transition('push', true, 'ltr');
  const rtl = core.transition('push', true, 'rtl');
  assert.equal(ltr.in.xPercent, 100);
  assert.equal(rtl.in.xPercent, -100);
  assert.equal(ltr.out.xPercent, -100);
});
test('transition: backwards reverses push', () => {
  assert.equal(core.transition('push', false, 'ltr').in.xPercent, -100);
});
test('transition: unknown name falls back to fade', () => {
  assert.deepEqual(core.transition('spin', true, 'ltr'), core.transition('fade', true, 'ltr'));
});
test('transition: none is instant', () => {
  assert.equal(core.transition('none', true, 'ltr').duration, 0);
});
test('sharedKeys keeps only keys on both slides', () => {
  assert.deepEqual(core.sharedKeys(['logo', 'num', 'x'], ['num', 'logo', 'y']), ['logo', 'num']);
  assert.deepEqual(core.sharedKeys(['a'], []), []);
});
test('splitWords keeps Hebrew order and punctuation', () => {
  assert.deepEqual(core.splitWords('ה-AI לא לקח, הוא הזיז.'), ['ה-AI', 'לא', 'לקח,', 'הוא', 'הזיז.']);
  assert.deepEqual(core.splitWords('  two   spaces '), ['two', 'spaces']);
});

test('formatElapsed', () => {
  assert.equal(core.formatElapsed(0), '00:00');
  assert.equal(core.formatElapsed(65000), '01:05');
  assert.equal(core.formatElapsed(3725000), '62:05');
});
