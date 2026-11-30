import string
import unittest
import passgen
import io
import json
from contextlib import redirect_stdout

import sys
from unittest import mock


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(sys, "argv", ["passgen"] + argv), \
         redirect_stdout(out), mock.patch.object(sys, "stderr", err):
        code = passgen.run()
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def test_pick_prints_only_password(self):
        code, out, _ = run_cli(["login", "--pick", "high3", "--no-delay"])
        self.assertEqual(code, 0)
        self.assertEqual(len(out.strip()), 32)

    def test_json_is_valid(self):
        code, out, _ = run_cli(["login", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["version"], passgen.__version__)

    def test_pick_invalid_choice(self):
        code, _, err = run_cli(["login", "--pick", "nope9"])
        self.assertEqual(code, 2)
        self.assertIn("--pick", err)

    def test_json_needs_keywords(self):
        code, _, err = run_cli(["--json"])
        self.assertEqual(code, 2)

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

class LeakTests(unittest.TestCase):
    def test_hibp_split_known_vector(self):
        prefix, suffix = passgen.hibp_split("password")
        self.assertEqual(prefix, "5BAA6")
        self.assertEqual(suffix, "1E4C9B93F3F0682250B6CF8331B7EE68FD8")

class LeakNetworkTests(unittest.TestCase):
    BODY = ("0018A45C4D1DEF81644B54AB7F969B88D65:1\r\n"
            "1E4C9B93F3F0682250B6CF8331B7EE68FD8:52256179\r\n"
            "00D4F6E8FA6EECAD2A3AA415EEC418D38EC:0")

    def test_count_found(self):
        self.assertEqual(
            passgen.hibp_count("1E4C9B93F3F0682250B6CF8331B7EE68FD8", self.BODY),
            52256179)

    def test_count_not_found(self):
        self.assertEqual(passgen.hibp_count("A" * 35, self.BODY), 0)

    def test_check_leak_uses_prefix_only(self):
        seen = []
        def fake(prefix):
            seen.append(prefix)
            return self.BODY
        self.assertEqual(passgen.check_leak("password", fetch=fake), 52256179)
        self.assertEqual(seen, ["5BAA6"])  # only 5 chars leave the machine

    def test_check_leak_network_failure(self):
        self.assertIsNone(passgen.check_leak("password", fetch=lambda p: None))

class LeakCliTests(unittest.TestCase):
    def test_render_leaks_output(self):
        leaks = [[0, 5, None]] * 3
        buf = io.StringIO()
        with redirect_stdout(buf):
            passgen.render_leaks(leaks, LEVELS)
        out = buf.getvalue()
        self.assertIn("not found", out)
        self.assertIn("seen 5x", out)
        self.assertIn("unavailable", out)

    def test_json_with_leaks(self):
        cols = passgen.generate(["putra"], LEVELS)
        bits = passgen.estimate_all(["putra"], LEVELS)
        leaks = [[0, 1, None] for _ in LEVELS]
        data = json.loads(passgen.render_json(cols, bits, LEVELS, leaks))
        self.assertEqual(data["levels"][0]["passwords"][1]["leaked_count"], 1)
        self.assertIsNone(data["levels"][0]["passwords"][2]["leaked_count"])

class AmbiguousTests(unittest.TestCase):
    CS = passgen.make_charset(True)

    def test_default_charset_unchanged(self):
        self.assertEqual(passgen.make_charset(False).pool, passgen.POOL)

    def test_no_ambiguous_in_any_style(self):
        for _ in range(100):
            for col in passgen.generate(["putra", "bakuti"], LEVELS, self.CS):
                for pw in col:
                    self.assertFalse(set(pw) & passgen.AMBIGUOUS, pw)

    def test_lengths_still_exact(self):
        cols = passgen.generate(["putra"], LEVELS, self.CS)
        for col, (_, n, _) in zip(cols, LEVELS):
            self.assertTrue(all(len(pw) == n for pw in col))

    def test_entropy_slightly_lower(self):
        a = passgen.estimate_bits("full_random", [], 32)
        b = passgen.estimate_bits("full_random", [], 32, self.CS)
        self.assertLess(b, a)

    def test_cli_flag(self):
        code, out, _ = run_cli(["putra", "--pick", "high3", "--no-ambiguous"])
        self.assertEqual(code, 0)
        self.assertFalse(set(out.strip()) & passgen.AMBIGUOUS)

class WordlistTests(unittest.TestCase):
    def test_real_wordlist_loads(self):
        words = passgen.load_wordlist()
        self.assertEqual(len(words), 7776)
        self.assertEqual(words[0], "abacus")

    def test_tampered_hash_rejected(self):
        with self.assertRaises(ValueError):
            passgen.load_wordlist(expected_sha256="0" * 64)

    def test_missing_file(self):
        with self.assertRaises(ValueError):
            passgen.load_wordlist(passgen.Path("nope.txt"))

class PassphraseTests(unittest.TestCase):
    WORDS = passgen.load_wordlist()

    def test_word_count_and_separator(self):
        p = passgen.make_passphrase(self.WORDS, 5, "-")
        self.assertEqual(len(p.split("-")), 5)
        self.assertTrue(all(w in self.WORDS for w in p.split("-")))

    def test_capitalize_and_digit(self):
        p = passgen.make_passphrase(self.WORDS, 4, " ", capitalize=True, digit=True)
        parts = p.split(" ")
        self.assertEqual(len(parts), 5)
        self.assertTrue(parts[-1].isdigit())
        self.assertTrue(all(w[0].isupper() for w in parts[:-1]))

    def test_entropy(self):
        self.assertAlmostEqual(passgen.passphrase_bits(7776, 5), 64.62, places=1)
        self.assertGreater(passgen.passphrase_bits(7776, 5, digit=True),
                           passgen.passphrase_bits(7776, 5))
        
    def test_unique(self):
        s = {passgen.make_passphrase(self.WORDS, 5) for _ in range(200)}
        self.assertEqual(len(s), 200)

    def test_default_output(self):
        code, out, _ = run_cli(["--passphrase"])
        self.assertEqual(code, 0)
        self.assertIn("bits", out)

    def test_json(self):
        code, out, _ = run_cli(["--passphrase", "--json", "--words", "6"])
        data = json.loads(out)
        self.assertEqual(len(data["passphrases"]), 3)
        self.assertEqual(len(data["passphrases"][0]["value"].split("-")), 6)

    def test_words_range(self):
        code, _, err = run_cli(["--passphrase", "--words", "2"])
        self.assertEqual(code, 2)

    def test_pick_rejected_with_passphrase(self):
        code, _, err = run_cli(["--passphrase", "--pick", "high3"])
        self.assertEqual(code, 2)

class RobustnessTests(unittest.TestCase):
    def test_check_all_fails_fast(self):
        calls = []
        def fake(pw, fetch=None):
            calls.append(pw)
            return None
        with mock.patch.object(passgen, "check_leak", fake):
            passgen.check_all([["a", "b"], ["c"]])
        self.assertEqual(len(calls), 1)

    def test_bad_count_returns_none(self):
        prefix, suffix = passgen.hibp_split("password")
        body = f"{suffix}:notanumber"
        self.assertIsNone(passgen.check_leak("password", fetch=lambda p: body))

    def test_copy_prompt_skipped_when_not_a_terminal(self):
        code, out, _ = run_cli(["maple", "--no-delay"])
        self.assertEqual(code, 0)
        self.assertNotIn("Copy which one", out)

    def test_read_key_raises_on_closed_stdin(self):
        class FakeStdin:
            def fileno(self):
                return 0
        with mock.patch.object(passgen, "msvcrt", None), \
             mock.patch.object(sys, "stdin", FakeStdin()), \
             mock.patch("os.read", return_value=b""):
            with self.assertRaises(EOFError):
                passgen._read_key()
        
if __name__ == "__main__":
    unittest.main()