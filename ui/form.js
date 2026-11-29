/* New-deck form logic (pure, tested in node). */
(function (root) {
  function validateNew(v) {
    const errors = {};
    if (!v.material || !v.material.trim()) errors.material = 'form.need-material';
    if (!(Number.isInteger(v.length) && v.length >= 5 && v.length <= 30)) errors.length = 'form.bad-length';
    if (!['present', 'read'].includes(v.purpose)) errors.purpose = 'form.bad-purpose';
    if (!['he', 'en'].includes(v.lang)) errors.lang = 'form.bad-lang';
    return errors;
  }
  function toRequest(v) {
    const words = (v.material || '').trim().split(/\s+/).slice(0, 5).join(' ');
    return {
      title: (v.title || '').trim() || words.slice(0, 80),
      lang: v.lang,
      material: v.material.trim(),
      choices: { audience: (v.audience || '').trim(), length: v.length, purpose: v.purpose, tone: (v.tone || '').trim() },
    };
  }
  const api = { validateNew, toRequest };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.DeckForm = api;
})(typeof window !== 'undefined' ? window : globalThis);
