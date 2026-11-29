import re, unittest
from helpers import ROOT
from studio import runner

SKILL = ROOT / '.claude' / 'skills' / 'build-deck'


class SkillTests(unittest.TestCase):
    def text(self):
        return '\n'.join(p.read_text(encoding='utf-8') for p in [SKILL / 'SKILL.md', *sorted((SKILL / 'references').glob('*.md'))])

    def test_frontmatter(self):
        head = (SKILL / 'SKILL.md').read_text(encoding='utf-8').split('---')[1]
        self.assertIn('name: build-deck', head)
        self.assertRegex(head, r'description: .{40,}')

    def test_references_exist(self):
        body = (SKILL / 'SKILL.md').read_text(encoding='utf-8')
        for ref in re.findall(r'references/([a-z-]+\.md)', body):
            self.assertTrue((SKILL / 'references' / ref).is_file(), ref)

    def test_helpers_mentioned_are_allowed(self):
        mentioned = set(re.findall(r'\b([a-z_]+\.py)\b', self.text()))
        allowed = {h.split('/')[-1] for h in runner.HELPERS}
        self.assertTrue(mentioned <= allowed, mentioned - allowed)

    def test_every_event_type_documented(self):
        from studio.events import SCHEMA
        doc = (SKILL / 'references' / 'events.md').read_text(encoding='utf-8')
        for name in SCHEMA:
            self.assertIn(f'`{name}`', doc)

    def test_layouts_documented_exist_in_css(self):
        css = (ROOT / 'deck-runtime' / 'layout.css').read_text(encoding='utf-8')
        doc = (SKILL / 'references' / 'slide-grammar.md').read_text(encoding='utf-8')
        for layout in set(re.findall(r'`(l-[a-z]+)`', doc)):
            self.assertIn('.' + layout, css)


if __name__ == '__main__':
    unittest.main()
