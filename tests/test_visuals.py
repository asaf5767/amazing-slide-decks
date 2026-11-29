import json, re, unittest
from helpers import temp_root, ROOT
from studio import visuals, checks


def fig(kind, data, attrs=''):
    return f"<figure class=\"viz\" data-viz=\"{kind}\" data-data='{json.dumps(data, ensure_ascii=False)}'{attrs}></figure>"


class VisualTests(unittest.TestCase):
    def ok(self, kind, data, rtl=True):
        html = visuals.expand(fig(kind, data), rtl)
        self.assertNotIn('viz-error', html, html[:300])
        self.assertNotIn('data-viz=', html)
        return html

    def bad(self, kind, data):
        html = visuals.expand(fig(kind, data), True)
        self.assertIn('viz-error', html)
        return html

    def test_line(self):
        html = self.ok('line', {'labels': ['2024', '2025', '2026'], 'series': [{'name': 'קוד', 'values': [46, 35, 23]}]})
        self.assertIn('<path', html)
        self.assertIn('data-anim="draw"', html)

    def test_line_length_mismatch(self):
        self.bad('line', {'labels': ['a', 'b'], 'series': [{'name': 'x', 'values': [1, 2, 3]}]})

    def test_donut(self):
        html = self.ok('donut', {'items': [{'label': 'קוד', 'value': 46}, {'label': 'בדיקה', 'value': 54}]})
        self.assertEqual(html.count('<circle class="seg'), 2)

    def test_donut_negative(self):
        self.bad('donut', {'items': [{'label': 'a', 'value': -1}, {'label': 'b', 'value': 3}]})

    def test_ring(self):
        html = self.ok('ring', {'value': 72, 'label': 'מהצוותים'})
        self.assertIn('data-anim="count"', html)

    def test_ring_out_of_range(self):
        self.bad('ring', {'value': 140, 'label': 'x'})

    def test_timeline(self):
        html = self.ok('timeline', {'items': [{'when': '2024', 'what': 'א'}, {'when': '2025', 'what': 'ב'}, {'when': '2026', 'what': 'ג'}]})
        self.assertEqual(html.count('class="tl-item"'), 3)

    def test_flow_arrow_follows_direction(self):
        rtl = self.ok('flow', {'steps': ['א', 'ב', 'ג']}, rtl=True)
        ltr = self.ok('flow', {'steps': ['a', 'b', 'c']}, rtl=False)
        self.assertIn('data-icon="arrow-left"', rtl)
        self.assertIn('data-icon="arrow-right"', ltr)
        self.assertEqual(rtl.count('class="flow-step"'), 3)

    def test_cycle(self):
        self.assertEqual(self.ok('cycle', {'steps': ['a', 'b', 'c', 'd']}).count('class="cy-step"'), 4)

    def test_cycle_too_many(self):
        self.bad('cycle', {'steps': list('abcdefghi')})

    def test_funnel_must_shrink(self):
        self.ok('funnel', {'items': [{'label': 'a', 'value': 100}, {'label': 'b', 'value': 40}]})
        self.bad('funnel', {'items': [{'label': 'a', 'value': 10}, {'label': 'b', 'value': 40}]})

    def test_matrix(self):
        html = self.ok('matrix', {'x': ['זול', 'יקר'], 'y': ['איטי', 'מהיר'], 'items': [{'label': 'אנחנו', 'x': .8, 'y': .9, 'accent': True}]})
        self.assertIn('mx-dot accent', html)

    def test_matrix_out_of_bounds(self):
        self.bad('matrix', {'x': ['a', 'b'], 'y': ['c', 'd'], 'items': [{'label': 'z', 'x': 2, 'y': .5}]})

    def test_compare(self):
        html = self.ok('compare', {'left': {'title': 'לפני', 'points': ['א']}, 'right': {'title': 'אחרי', 'points': ['ב'], 'accent': True}})
        self.assertIn('cmp-side accent', html)

    def test_pictogram(self):
        html = self.ok('pictogram', {'icon': 'user', 'total': 10, 'filled': 3, 'label': '3 מתוך 10'})
        self.assertEqual(html.count('data-icon="user"'), 10)

    def test_unknown_kind(self):
        self.bad('spaceship', {})

    def test_bad_json(self):
        self.assertIn('viz-error', visuals.expand("<figure class=\"viz\" data-viz=\"ring\" data-data='{nope'></figure>", True))

    def test_text_escaped(self):
        html = self.ok('flow', {'steps': ['<script>x</script>', 'b']})
        self.assertNotIn('<script>', html)


class VisualCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp_root()

    def test_viz_error_reported_by_checks(self):
        found = {i['kind'] for i in checks.check_fragments([ROOT / 'tests/fixtures/slides/viz_error.html'])}
        self.assertIn('viz_error', found)


if __name__ == '__main__':
    unittest.main()


class LineLabelTests(unittest.TestCase):
    def test_converging_end_labels_do_not_stack(self):
        html = visuals.expand(fig('line', {'labels': ['a', 'b'], 'series': [{'name': 'x', 'values': [10, 41]}, {'name': 'y', 'values': [50, 42]}]}), True)
        ys = sorted(float(v) for v in re.findall(r'<text x="[\d.]+" y="([\d.]+)" class="val', html))
        self.assertGreaterEqual(ys[1] - ys[0], 56)


class ShowcaseTests(unittest.TestCase):
    """The showcase uses every visual component and mockup; it must stay clean in every look."""
    def test_showcase_clean_in_every_look(self):
        import shutil
        from studio import deck, looks
        root = temp_root()
        for card in looks.list_looks():
            folder = root / 'projects' / '0000000005c0'
            shutil.rmtree(folder, ignore_errors=True)
            shutil.copytree(ROOT / 'examples' / 'showcase', folder)
            deck.set_look('0000000005c0', card['slug'])
            self.assertEqual(checks.check('0000000005c0'), [], card['slug'])
