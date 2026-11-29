const test = require('node:test');
const assert = require('node:assert');
const { validateNew, toRequest } = require('../../ui/form.js');

const good = { title: 'מצגת', material: 'חומר', lang: 'he', purpose: 'present', length: 8, audience: 'צוות', tone: 'חם' };

test('valid form has no errors', () => assert.deepEqual(validateNew(good), {}));
test('material required', () => assert.equal(validateNew({ ...good, material: '  ' }).material, 'form.need-material'));
test('title falls back to first words of material', () => {
  const r = toRequest({ ...good, title: '', material: 'למה כדאי ללמוד לבשל בבית ועוד הרבה מילים' });
  assert.equal(r.title, 'למה כדאי ללמוד לבשל בבית');
});
test('request shape matches /api/new-deck', () => {
  const r = toRequest(good);
  assert.deepEqual(Object.keys(r).sort(), ['choices', 'lang', 'material', 'title']);
  assert.deepEqual(r.choices, { audience: 'צוות', length: 8, purpose: 'present', tone: 'חם' });
});
test('length must be 5..30', () => assert.equal(validateNew({ ...good, length: 40 }).length, 'form.bad-length'));
