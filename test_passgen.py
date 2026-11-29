import re
import string
import unittest
import passgen
import io
import json
from contextlib import redirect_stdout

KEY_SETS = [
    ["a"],
    ["putra"],
    ["putra", "bakuti", "sunda"],
    ["login", "ke", "github", "extra", "more"],
    ["averyveryverylongkeywordthatexceedsevenlength"],
]
ALLOWED = set(passgen.POOL)

LEVELS = passgen.default_levels()

class LengthTests(unittest.TestCase):
    def test_every_style_has_exact_length(self):
        for name, n, styles in LEVELS:
            for fn in styles:
                for keys in KEY_SETS:
                    for _ in range(100):
                        pw = fn(keys, n)
                        self.assertEqual(len(pw), n, (name, fn.__name__, keys, pw))

    def test_generate_shape(self):
        cols = passgen.generate(["putra"], LEVELS)
        self.assertEqual(len(cols), len(LEVELS))
        for (name, n, _), col in zip(LEVELS, cols):
            self.assertEqual(len(col), passgen.ROWS)
            self.assertTrue(all(len(pw) == n for pw in col))

class CharacterTests(unittest.TestCase):
    def test_only_allowed_characters(self):
        for _ in range(100):
            for col in passgen.generate(["putra", "bakuti"], LEVELS):
                for pw in col:
                    self.assertTrue(set(pw) <= ALLOWED, pw)

    def test_full_random_has_all_classes(self):
        for _ in range(300):
            pw = passgen.full_random([], 32)
            self.assertTrue(any(c in string.ascii_lowercase for c in pw))
            self.assertTrue(any(c in string.ascii_uppercase for c in pw))
            self.assertTrue(any(c in string.digits for c in pw))
            self.assertTrue(any(c in passgen.SYM for c in pw))

    def test_full_random_is_unique(self):
        results = {passgen.full_random([], 32) for _ in range(200)}
        self.assertEqual(len(results), 200)

    def test_easy_starts_with_keyword(self):
        pw = passgen.easy(["putra"], 16)
        self.assertTrue(pw.startswith("Putra"))

class HelperTests(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(passgen.clean(" Putra!! 99 "), "putra99")
        self.assertEqual(passgen.clean("!!!"), "")

    def test_parse_choice_valid(self):
        self.assertEqual(passgen.parse_choice("high 3", LEVELS), (2, 2))
        self.assertEqual(passgen.parse_choice("h3", LEVELS), (2, 2))
        self.assertEqual(passgen.parse_choice("m1", LEVELS), (1, 0))
        self.assertEqual(passgen.parse_choice("weak 2", LEVELS), (0, 1))

    def test_custom_length(self):
        for col in passgen.generate(["putra"], passgen.custom_levels(20)):
            self.assertTrue(all(len(pw) == 20 for pw in col))

    def test_custom_choice(self):
        self.assertEqual(passgen.parse_choice("c2", passgen.custom_levels(20)), (0, 1))

    def test_parse_choice_invalid(self):
        for bad in ["", "x9", "high 4", "high", "not-a-valid-choice-123", "h 3 3"]:
            self.assertIsNone(passgen.parse_choice(bad, LEVELS), bad)

class VersionTests(unittest.TestCase):
    def test_version_format(self):
        self.assertRegex(passgen.__version__, r"^\d+\.\d+\.\d+$")

    def test_list_versions_sorted_and_has_current(self):
        versions = passgen.list_versions()
        self.assertIn(passgen.__version__, versions)
        as_tuples = [tuple(map(int, v.split("."))) for v in versions]
        self.assertEqual(as_tuples, sorted(as_tuples))

    def test_version_file_matches_code(self):
        path = passgen.Path(passgen.__file__).parent / "VERSION"
        if path.is_file():
            self.assertEqual(path.read_text(encoding="utf-8").strip(),
                             passgen.__version__)
            
    def test_list_versions_never_newer_than_current(self):
        current = tuple(map(int, passgen.__version__.split(".")))
        for v in passgen.list_versions():
            self.assertLessEqual(tuple(map(int, v.split("."))), current)

class Feature120Tests(unittest.TestCase):
    def test_entropy_random_beats_keyword_rows(self):
        keys = ["putra", "bakuti"]
        easy = passgen.estimate_bits("easy", keys, 16)
        rnd = passgen.estimate_bits("full_random", keys, 16)
        self.assertGreater(rnd, easy)

    def test_parse_choice_compact(self):
        self.assertEqual(passgen.parse_choice("high3", LEVELS), (2, 2))
        self.assertIsNone(passgen.parse_choice("high4", LEVELS))

class EntropyTests(unittest.TestCase):
    def test_every_style_name_is_known(self):
        known = {"easy", "leet", "hard", "full_random"}
        for _, _, styles in LEVELS + passgen.custom_levels(20):
            for fn in styles:
                self.assertIn(fn.__name__, known)

    def test_estimate_all_shape(self):
        bits = passgen.estimate_all(["putra"], LEVELS)
        self.assertEqual(len(bits), len(LEVELS))
        self.assertTrue(all(len(row) == passgen.ROWS for row in bits))

class OutputTests(unittest.TestCase):
    def test_security_label(self):
        self.assertEqual(passgen.security_label(10), "weak")
        self.assertEqual(passgen.security_label(60), "fair")
        self.assertEqual(passgen.security_label(120), "strong")

    def test_json_shape(self):
        cols = passgen.generate(["putra"], LEVELS)
        bits = passgen.estimate_all(["putra"], LEVELS)
        data = json.loads(passgen.render_json(cols, bits, LEVELS))
        self.assertEqual(data["version"], passgen.__version__)
        self.assertEqual(len(data["levels"]), len(LEVELS))
        first = data["levels"][0]["passwords"][0]
        self.assertIn("entropy_bits_estimate", first)
        self.assertIn("security", first)
        self.assertNotIn("entropy_bits", first)

    def test_render_runs_and_mentions_rows(self):
        cols = passgen.generate(["putra"], LEVELS)
        bits = passgen.estimate_all(["putra"], LEVELS)
        buf = io.StringIO()
        with redirect_stdout(buf):
            passgen.render(cols, LEVELS, bits)
        out = buf.getvalue()
        self.assertIn("Result generate", out)
        self.assertIn("Estimated entropy", out)
        for col in cols:
            for pw in col:
                self.assertIn(pw, out)

    def test_pick_resolves_to_a_password(self):
        cols = passgen.generate(["putra"], LEVELS)
        tier, row = passgen.parse_choice("high3", LEVELS)
        self.assertEqual(len(cols[tier][row]), 32)

if __name__ == "__main__":
    unittest.main()