import json, re, unittest
from helpers import ROOT
from studio import visuals, icons

REFS = ROOT / '.claude' / 'skills' / 'build-deck' / 'references'
RUNTIME = (ROOT / 'deck-runtime' / 'runtime.js').read_text(encoding='utf-8')


class VocabularyTests(unittest.TestCase):
    def test_every_viz_kind_documented_and_real(self):
        doc = (REFS / 'visuals.md').read_text(encoding='utf-8')
        documented = set(re.findall(r'data-viz="([a-z-]+)"', doc))
        self.assertEqual(documented, set(visuals.KINDS))

    def test_every_documented_anim_exists_in_runtime(self):
        doc = (REFS / 'motion.md').read_text(encoding='utf-8')
        names = set(re.findall(r'^\| `([a-z]+)` \|', doc, re.M))
        self.assertGreaterEqual(len(names), 12)
        for name in names:
            self.assertTrue(f"'{name}'" in RUNTIME, name)

    def test_documented_icons_exist(self):
        doc = (REFS / 'icons.md').read_text(encoding='utf-8')
        listed = set(re.findall(r'`([a-z0-9-]+)`', doc))
        self.assertTrue(listed <= set(icons.names()), listed - set(icons.names()))
        self.assertGreaterEqual(len(listed), 100)

    def test_visual_examples_are_valid(self):
        doc = (REFS / 'visuals.md').read_text(encoding='utf-8')
        for block in re.findall(r"<figure[^\n]*?</figure>", doc):
            self.assertNotIn('viz-error', visuals.expand(block, True), block[:80])


if __name__ == '__main__':
    unittest.main()
