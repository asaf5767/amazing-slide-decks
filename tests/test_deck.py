import json, unittest
from helpers import temp_root
from studio import deck, paths

VALID = {"audience": "צוות", "length": 8, "purpose": "present", "tone": "חם"}


class DeckTests(unittest.TestCase):
    def setUp(self):
        self.root = temp_root()

    def read(self, pid, name):
        return (paths.projects() / pid / name).read_text(encoding='utf-8')

    def test_create_hebrew_sets_rtl(self):
        pid = deck.create("מצגת", "he", "חומר", VALID)
        d = deck.load(pid)
        self.assertEqual(d["dir"], "rtl")
        self.assertEqual(d["slides"], [])
        self.assertEqual(d["title"], "מצגת")

    def test_create_english_sets_ltr(self):
        self.assertEqual(deck.load(deck.create("Deck", "en", "m", VALID))["dir"], "ltr")

    def test_material_truncated(self):
        pid = deck.create("x", "en", "a" * 100000, VALID)
        self.assertLessEqual(len(self.read(pid, "material.md")), deck.MAX_MATERIAL_CHARS)

    def test_rejects_bad_length(self):
        with self.assertRaises(deck.DeckError):
            deck.create("x", "en", "m", {**VALID, "length": 99})

    def test_rejects_bad_purpose(self):
        with self.assertRaises(deck.DeckError):
            deck.create("x", "en", "m", {**VALID, "purpose": "party"})

    def test_rejects_bad_language(self):
        with self.assertRaises(deck.DeckError):
            deck.create("x", "fr", "m", VALID)

    def test_rejects_empty_material(self):
        with self.assertRaises(deck.DeckError):
            deck.create("x", "en", "   ", VALID)

    def test_add_slide_numbers_files(self):
        pid = deck.create("x", "he", "m", VALID)
        s1 = deck.add_slide(pid, "כותרת", "<section class='slide'>א</section>")
        s2 = deck.add_slide(pid, "שנייה", "<section class='slide'>ב</section>", notes="הערה")
        self.assertEqual(s1["file"], "slides/01.html")
        self.assertEqual(s2["file"], "slides/02.html")
        d = deck.load(pid)
        self.assertEqual([s["headline"] for s in d["slides"]], ["כותרת", "שנייה"])
        self.assertEqual(d["slides"][1]["notes"], "הערה")
        self.assertIn("ב", self.read(pid, "slides/02.html"))

    def test_replace_slide_keeps_position(self):
        pid = deck.create("x", "he", "m", VALID)
        deck.add_slide(pid, "a", "<section class='slide'>1</section>")
        deck.add_slide(pid, "b", "<section class='slide'>2</section>")
        deck.replace_slide(pid, 1, "a2", "<section class='slide'>1b</section>")
        d = deck.load(pid)
        self.assertEqual(d["slides"][0]["headline"], "a2")
        self.assertIn("1b", self.read(pid, "slides/01.html"))

    def test_list_all(self):
        deck.create("one", "he", "m", VALID)
        deck.create("two", "en", "m", VALID)
        self.assertEqual(sorted(d["title"] for d in deck.list_all()), ["one", "two"])

    def test_unknown_project(self):
        with self.assertRaises(deck.DeckError):
            deck.load("../../etc")

    def test_set_look(self):
        pid = deck.create("x", "he", "m", VALID)
        deck.set_look(pid, "ink-and-ember")
        self.assertEqual(deck.load(pid)["look"], "ink-and-ember")


if __name__ == '__main__':
    unittest.main()
