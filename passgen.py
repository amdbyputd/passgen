#!/usr/bin/env python3
"""passgen - generate passwords from your own keywords."""
from __future__ import annotations

import argparse
import os
import secrets
import shutil
import string
import subprocess
import sys
import time
import hashlib
from contextlib import contextmanager
from datetime import datetime

try:
    import msvcrt  # Windows
except ImportError:
    msvcrt = None

try:
    import select
    import termios  # Linux / macOS
    import tty
except ImportError:
    select = termios = tty = None

import re
import runpy
from pathlib import Path

import json
import math
import urllib.request
import urllib.error
import http.client

__version__ = "1.6.2"
APP = "passgen"
RELEASES = Path(__file__).parent / "release"

# constants
SYM = "!@#$%^&*-_=+?."
DIGITS = string.digits
ALNUM = string.ascii_letters + string.digits
POOL = ALNUM + SYM
LEET = str.maketrans("aioes", "@103$")
ROWS = 3
HINT = "(Enter on an empty keyword to generate, or add more)"

DIM, BOLD, GREEN, CYAN, YELLOW = "2", "1", "32", "36", "33"
USE_COLOR = False

AMBIGUOUS = set("lI1O0o")

from typing import NamedTuple
class Charset(NamedTuple):
    lower: str
    upper: str
    digits: str
    sym: str
    leet: dict
    @property
    def alnum(self) -> str:
        return self.lower + self.upper + self.digits
    @property
    def pool(self) -> str:
        return self.alnum + self.sym

def make_charset(no_ambiguous: bool = False) -> Charset:
    def strip(s: str) -> str:
        return "".join(c for c in s if c not in AMBIGUOUS) if no_ambiguous else s
    leet = str.maketrans("aes", "@3$") if no_ambiguous else LEET
    return Charset(strip(string.ascii_lowercase), strip(string.ascii_uppercase),
                   strip(DIGITS), SYM, leet)

DEFAULT = make_charset(False)

# terminal
def init_terminal(no_color: bool = False) -> None:
    """Decide whether to use ANSI colors and enable them on Windows."""
    global USE_COLOR
    USE_COLOR = (
        sys.stdout.isatty()
        and not no_color
        and not os.environ.get("NO_COLOR")
    )
    if USE_COLOR and os.name == "nt":
        os.system("")  # enables ANSI in Windows Terminal / PowerShell

def paint(text: str, code: str | None) -> str:
    return f"\033[{code}m{text}\033[0m" if USE_COLOR and code else text

# generation
def pad(s: str, n: int, cs: Charset = DEFAULT, pool: str | None = None) -> str:
    extra = n - len(s)
    if pool is not None:
        return s + rand(extra, pool)
    return s + rand(min(extra, 4), cs.digits) + rand(max(extra - 4, 0), cs.alnum)

def easy(keys, n, cs: Charset = DEFAULT) -> str:
    base = "".join(k.capitalize() for k in keys)
    return pad(base[: n - 2], n, cs)

def leet(keys, n, cs: Charset = DEFAULT) -> str:
    body = "".join(k.capitalize() for k in keys).translate(cs.leet)[: n - 3]
    return pad(rand(1, cs.sym) + body, n - 1, cs) + rand(1, cs.sym)

def hard(keys, n, cs: Charset = DEFAULT) -> str:
    base = "".join(keys).translate(cs.leet)[: n // 2]
    mixed = "".join(
        ch.upper() if ch.isalpha() and ch.upper() in cs.upper and secrets.randbelow(2) else ch
        for ch in base
    )
    return shuffle(pad(mixed, n, cs, cs.pool))

def full_random(keys, n, cs: Charset = DEFAULT) -> str:
    chars = [rand(1, cs.lower), rand(1, cs.upper), rand(1, cs.digits), rand(1, cs.sym)]
    return shuffle("".join(chars) + rand(n - 4, cs.pool))

def generate(keys, levels, cs: Charset = DEFAULT):
    cols = [[fn(keys, n, cs) for fn in styles] for _, n, styles in levels]
    for (name, n, _), col in zip(levels, cols):
        if any(len(pw) != n for pw in col):
            raise RuntimeError(f"internal error: wrong length in level '{name}'")
    return cols

def rand(n: int, pool: str = POOL) -> str:
    return "".join(secrets.choice(pool) for _ in range(n))

def shuffle(s: str) -> str:
    chars = list(s)
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)

def clean(text: str) -> str:
    allowed = string.ascii_lowercase + string.digits
    return "".join(ch for ch in text.lower() if ch in allowed)

def default_levels() -> list:
    return [
        ("weak", 8, (easy, leet, hard)),
        ("moderate", 16, (easy, leet, hard)),
        ("high", 32, (leet, hard, full_random)),
    ]

def custom_levels(n: int) -> list:
    return [("custom", n, (leet, hard, full_random))]

def _lg(s: str) -> float:
    return math.log2(len(s))

def _fill_bits(extra: int, cs: Charset) -> float:
    extra = max(extra, 0)
    return min(extra, 4) * _lg(cs.digits) + max(extra - 4, 0) * _lg(cs.alnum)

def estimate_bits(style: str, keys, n: int, cs: Charset = DEFAULT) -> float:
    base = "".join(k.capitalize() for k in keys)
    if style == "easy":
        return _fill_bits(n - min(len(base), n - 2), cs)
    if style == "leet":
        kept = len(base.translate(cs.leet)[: n - 3])
        return _fill_bits(n - 2 - kept, cs) + 2 * _lg(cs.sym)
    if style == "hard":
        kept = "".join(keys).translate(cs.leet)[: n // 2]
        case_bits = sum(1 for ch in kept if ch.isalpha() and ch.upper() in cs.upper)
        return case_bits + (n - len(kept)) * _lg(cs.pool)
    return (_lg(cs.lower) + _lg(cs.upper) + _lg(cs.digits) + _lg(cs.sym)
            + (n - 4) * _lg(cs.pool))

def estimate_all(keys, levels, cs: Charset = DEFAULT):
    return [[estimate_bits(fn.__name__, keys, n, cs) for fn in styles]
            for _, n, styles in levels]

# hashing
WORDLIST = Path(__file__).parent / "eff_large_wordlist.txt"
WORDLIST_SHA256 = "ADDD35536511597A02FA0A9FF1E5284677B8883B83E986E43F15A3DB996B903E"
WORDLIST_SIZE = 7776

def load_wordlist(path: Path = WORDLIST, expected_sha256: str | None = WORDLIST_SHA256) -> list[str]:
    """Load the EFF list. Raises ValueError if missing, altered, or truncated."""
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise ValueError(f"wordlist not found: {path}") from e
    if expected_sha256 and hashlib.sha256(raw).hexdigest().upper() != expected_sha256.upper():
        raise ValueError("wordlist hash mismatch (file changed or corrupted)")
    words = []
    for line in raw.decode("utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit():
            words.append(parts[1])
    if len(set(words)) != len(words):
        raise ValueError("wordlist contains duplicate words")
    return words

def make_passphrase(words: list[str], count: int = 5, sep: str = "-",
                    capitalize: bool = False, digit: bool = False) -> str:
    chosen = [secrets.choice(words) for _ in range(count)]
    if capitalize:
        chosen = [w.capitalize() for w in chosen]
    phrase = sep.join(chosen)
    if digit:
        phrase += sep + str(secrets.randbelow(10))
    return phrase

def passphrase_bits(size: int, count: int, digit: bool = False) -> float:
    bits = count * math.log2(size)
    return bits + (math.log2(10) if digit else 0.0)

# clipboard
def _is_wsl() -> bool:
    try:
        return "microsoft" in Path("/proc/version").read_text(errors="ignore").lower()
    except OSError:
        return False

def copy_to_clipboard(text: str) -> bool:
    if os.name == "nt":
        cmd, data = ["clip"], text.encode("utf-16")
    else:
        data = text.encode("utf-8")
        if sys.platform == "darwin":
            cmd = ["pbcopy"]
        else:
            cmd = next(
                (c for c in (["wl-copy"], ["xclip", "-selection", "clipboard"],
                             ["xsel", "-ib"]) if shutil.which(c[0])),
                None,
            )
            if cmd is None and _is_wsl() and shutil.which("clip.exe"):
                cmd = ["clip.exe"]
    if not cmd:
        return False
    try:
        subprocess.run(cmd, input=data, check=True)
        return True
    except (subprocess.SubprocessError, OSError):
        return False

# keyboard input
@contextmanager
def _cbreak():
    """Put the terminal in single-key mode for the whole line (Unix only)."""
    if not termios:
        yield
        return
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        yield
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)

def _read_key() -> str:
    """Read one key. Returns '' for keys we ignore (arrows, F-keys)."""
    if msvcrt:
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            msvcrt.getwch()
            return ""
        return ch
    fd = sys.stdin.fileno()
    raw = os.read(fd, 1)
    if not raw:
        raise EOFError
    ch = raw.decode("utf-8", "ignore")
    if ch == "\x1b":  # escape sequence: drain the rest
        while select.select([fd], [], [], 0.01)[0]:
            os.read(fd, 1)
        return ""
    return ch

def read_keyword(prompt: str, hint: str) -> str:
    """input() with a placeholder hint that disappears on the first keystroke."""
    interactive = sys.stdin.isatty() and USE_COLOR and (msvcrt or termios)
    if not interactive:
        return input(prompt)

    def show_hint() -> None:
        sys.stdout.write(paint(hint, DIM) + f"\033[{len(hint)}D")

    sys.stdout.write(prompt)
    show_hint()
    sys.stdout.flush()

    buf: list[str] = []
    with _cbreak():
        while True:
            ch = _read_key()
            if ch in ("\r", "\n"):
                sys.stdout.write("\033[K\n")
                sys.stdout.flush()
                return "".join(buf)
            if ch == "\x03":
                sys.stdout.write("\n")
                raise KeyboardInterrupt
            if ch in ("\x04", "\x1a"):
                sys.stdout.write("\n")
                raise EOFError
            if ch in ("\x08", "\x7f"):
                if buf:
                    buf.pop()
                    sys.stdout.write("\b \b")
                    if not buf:
                        show_hint()
            elif ch.isascii() and ch.isalnum():  # same rule as clean()
                if not buf:
                    sys.stdout.write("\033[K")
                buf.append(ch)
                sys.stdout.write(ch)
            sys.stdout.flush()

def ask_values() -> list[str]:
    print("Type Keywords")
    print("-------------")
    keys: list[str] = []
    while True:
        v = clean(read_keyword(f"keyword {len(keys) + 1} -> ", HINT))
        if not v:
            if keys:
                return keys
            print("keyword 1 is required.")
            continue
        keys.append(v)

# output
def banner() -> None:
    script = os.path.basename(sys.argv[0])
    print(paint(f"{APP} v{__version__}  -  password generator", BOLD))
    print(paint("-" * 44, DIM))
    print(paint(f"Run: python {script} --info for guide", DIM))
    print(paint("Copy after result: <weak|moderate|high> <1|2|3>", DIM))
    print(paint("  example: high 3 or h3", DIM))
    print()

def show_info() -> None:
    line = "-" * 60
    print("Let's generate your password")
    print(line)
    print("Create passwords from your own keywords, from easy to remember")
    print("to fully random.")
    print()
    print("Usage")
    print("  Press Enter on an empty keyword to start generating.")
    print("  Keyword 1 is required; all other keywords are optional.")
    print("  Remaining characters are filled with random ones.")
    print("  Only letters and digits are accepted in keywords.")
    print()
    print("Strength levels")
    for name, n, _ in default_levels():
        print(f"  {name.capitalize():<10}{n} characters")
    print()
    print("Row styles")
    print("  1   Easy to remember")
    print("  2   Leetspeak + symbols")
    print("  3   Scrambled (High: fully random, no keywords)")
    print()
    print("Copy to clipboard")
    print("  After the result, type <level> <row>, e.g. high 3")
    print("  Short form also works: w1, m2, h3. Press Enter to skip.")
    print()
    print("Security notes")
    print("  - Store the result in a password manager.")
    print("  - Never share your generated passwords.")
    print("  - Keywords typed as arguments stay in your shell history.")
    print()
    print("Passphrase mode")
    print("  python passgen.py --passphrase")
    print("  Builds passphrases from random words (EFF Large Wordlist, 7776 words).")
    print("  Your keywords are not used; the strength comes from the random words.")
    print("  Options: --words N (4-10), --sep X, --capitalize, --digit")
    print("  About 12.9 bits per word: 5 words is ~65 bits, 6 words ~78 bits.")
    print()

def loading(seconds: float = 2) -> None:
    if not sys.stdout.isatty():
        return
    utf = (sys.stdout.encoding or "").lower().startswith("utf")
    frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏" if utf else "|/-\\"
    steps = ["Collecting entropy", "Mixing keywords", "Finalizing"]
    end, i = time.time() + seconds, 0
    while time.time() < end:
        msg = steps[min(i // 8, len(steps) - 1)]
        sys.stdout.write(f"\r{paint(frames[i % len(frames)], CYAN)} {msg}...   ")
        sys.stdout.flush()
        time.sleep(0.08)
        i += 1
    sys.stdout.write("\r" + " " * 40 + "\r")
    sys.stdout.flush()

def result_info(keys: list[str], mode: str) -> None:
    filled = ", ".join(f'k{i}="{str(len(keys) >= i).lower()}"' for i in (1, 2, 3))
    if len(keys) > 3:
        filled += f" (+{len(keys) - 3} more)"

    short = sum(len(k) for k in keys) < 4
    status = paint("Warning: keywords are very short", YELLOW) if short else paint("Ok", GREEN)

    rows = [
        ("Status", status),
        ("Option", mode),
        ("Filled", filled),
        ("Generate", f"{len(keys)} keyword(s) + random fill"),
        ("Date", datetime.now().strftime("%d-%m-%Y %H:%M:%S")),
    ]
    title = "Result information"
    print(paint(title, BOLD))
    print(paint("-" * len(title), DIM))
    for label, value in rows:
        print(f"{paint(label.ljust(9), DIM)}: {value}")
    print()

def security_label(bits: float) -> str:
    if bits < 40:
        return "weak"
    if bits < 80:
        return "fair"
    return "strong"

def render_leaks(leaks, levels) -> None:
    print(paint("Leak check (Have I Been Pwned, only a 5-char hash prefix was sent)", DIM))
    names = [name.capitalize() for name, _, _ in levels]
    for i in range(ROWS):
        parts = []
        for name, col in zip(names, leaks):
            c = col[i]
            if c is None:
                text = "unavailable"
            elif c == 0:
                text = "not found"
            else:
                text = paint(f"seen {c:,}x", YELLOW)
            parts.append(f"{name}: {text}")
        print(paint(f"{i + 1}. ", DIM) + "   ".join(parts))
    print(paint("Not found does not guarantee safety; it only means not in known leaks.", DIM))
    print()

def render(cols, levels, bits=None) -> None:
    heads = ["Type"] + [name.capitalize() for name, _, _ in levels]
    widths = [6] + [max(len(name), n, 12) + 3 for name, n, _ in levels]
    ncols = len(heads)

    rows = [heads, ["-" * len(h) for h in heads]]
    for i in range(ROWS):
        rows.append([f"{i + 1}."] + [col[i] for col in cols])

    def fmt(cells: list[str], styles: list[str | None]) -> str:
        out = []
        for idx, cell in enumerate(cells):
            last = idx == len(cells) - 1
            text = cell if last else cell.ljust(widths[idx])  # pad BEFORE coloring
            out.append(paint(text, styles[idx]))
        return "".join(out)

    plain = ["".join(c.ljust(w) for c, w in zip(r, widths)).rstrip() for r in rows]
    total = max(len(s) for s in plain)  # real table width

    print(paint("-" * total, DIM))
    print("Result generate".center(total).rstrip())
    print(paint("-" * total, DIM))
    print()
    print(fmt(rows[0], [BOLD] * ncols))
    print(fmt(rows[1], [DIM] * ncols))
    for r_idx in range(2, 2 + ROWS):
        is_last = r_idx == 1 + ROWS
        # kolom terakhir (tingkat tertinggi) baris 3 berwarna hijau
        styles = [DIM] + [None] * (ncols - 2) + [GREEN if is_last else None]
        print(fmt(rows[r_idx], styles))

    if bits:
        print()
        print(paint("Estimated entropy (bits, keywords counted as known)", DIM))
        for i in range(ROWS):
            row = [f"{i + 1}."] + [f"~{col[i]:.0f} {security_label(col[i])}" for col in bits]
            print(paint("".join(c.ljust(w) for c, w in zip(row, widths)).rstrip(), DIM))
        print(paint("Under 60 bits is guessable offline; aim for 80+ on important accounts.", DIM))

    print()
    if len(levels) == 3:
        print(paint("Rows 1-2 are memorable but low security: they contain your keywords.", YELLOW))
        print(paint("Weak/Moderate row 3 is scrambled but still uses your keywords.", YELLOW))
        print(paint("Only High row 3 is fully random. Use it for important accounts.", YELLOW))
    else:
        print(paint("Rows 1-2 contain your keywords; only row 3 is fully random.", YELLOW))
    print()

def parse_choice(choice: str, levels: list) -> tuple[int, int] | None:
    """'high 3' / 'high3' / 'h3' -> (level index, row index), or None."""
    m = re.fullmatch(r"([a-z]+)\s*(\d)", choice.strip().lower())
    if not m:
        return None
    word, row = m.group(1), int(m.group(2))
    if not 1 <= row <= ROWS:
        return None
    match = [i for i, (name, _, _) in enumerate(levels) if name.startswith(word)]
    return (match[0], row - 1) if len(match) == 1 else None

def offer_copy(cols, levels) -> None:
    hint = f"{levels[-1][0][0]}3"
    try:
        choice = input(f"Copy which one? (e.g. {hint}, Enter to skip) -> ").strip().lower()
    except EOFError:
        return
    if not choice:
        return
    picked = parse_choice(choice, levels)
    if not picked:
        names = "|".join(name for name, _, _ in levels)
        print(f"Invalid choice. Use: <{names}> <1|2|3>, e.g. {hint}")
        return
    tier, row = picked
    ok = copy_to_clipboard(cols[tier][row])
    print("Copied to clipboard." if ok else "Clipboard is not available on this system.")

def hibp_split(password: str) -> tuple[str, str]:
    """SHA-1 hash, split into 5-char prefix and 35-char suffix (uppercase)."""
    # SHA-1 is required by the HIBP k-anonymity API; it is not used to store passwords.
    digest = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    return digest[:5], digest[5:]

# network function
HIBP_URL = "https://api.pwnedpasswords.com/range/"

def hibp_fetch(prefix: str, timeout: float = 5.0) -> str | None:
    """Download the suffix list for a 5-char prefix. None if unavailable."""
    req = urllib.request.Request(
        HIBP_URL + prefix,
        headers={"Add-Padding": "true", "User-Agent": f"{APP}/{__version__}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError, OSError,
            http.client.HTTPException, UnicodeDecodeError):
        return None

def hibp_count(suffix: str, body: str) -> int:
    """Find our suffix in the API response. 0 if not found."""
    for line in body.splitlines():
        sfx, _, count = line.partition(":")
        if sfx.strip().upper() == suffix:
            return int(count.strip() or 0)
    return 0

def check_leak(password: str, fetch=hibp_fetch) -> int | None:
    """Times the password was seen in known leaks, or None if the check failed."""
    prefix, suffix = hibp_split(password)
    body = fetch(prefix)
    if body is None:
        return None
    try:
        return hibp_count(suffix, body)
    except ValueError:
        return None

def check_all(cols: list[list[str]]) -> list[list[int | None]]:
    out, offline = [], False
    for col in cols:
        row = []
        for pw in col:
            r = None if offline else check_leak(pw)
            offline = offline or r is None
            row.append(r)
        out.append(row)
    return out

# versions
def list_versions() -> list[str]:
    """Versi di release/vX.Y.Z/passgen.py, urut lama -> baru, maksimal versi aktif."""
    current = tuple(int(x) for x in __version__.split("."))
    found = []
    for d in RELEASES.glob("v*"):
        m = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", d.name)
        if not (m and (d / "passgen.py").is_file()):
            continue
        ver = tuple(int(x) for x in m.groups())
        if ver <= current:  # abaikan folder yang lebih baru dari versi aktif
            found.append(ver)
    if current not in found:
        found.append(current)
    return [".".join(map(str, v)) for v in sorted(found)]

def choose_version() -> int:
    versions = list_versions()
    print("Available versions (old -> new)")
    print("-------------------------------")
    print("  " + " -> ".join(f"v{v}" for v in versions))
    print()
    for i, v in enumerate(versions, 1):
        tag = "  (current)" if v == __version__ else ""
        print(f"  {i}. v{v}{tag}")
    try:
        pick = input("\nRun which version? (number, Enter to cancel) -> ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.")
        return 0
    if not pick.isdigit() or not 1 <= int(pick) <= len(versions):
        print("Cancelled.")
        return 0
    chosen = versions[int(pick) - 1]
    if chosen == __version__:
        print(f"Already running the current version (v{__version__}).")
        return 0

    target = RELEASES / f"v{chosen}" / "passgen.py"
    if not target.is_file():
        print(f"File not found: {target}", file=sys.stderr)
        return 1
    old_argv = sys.argv
    sys.argv = [str(target)]  # versi lama tidak boleh melihat --versions
    try:
        runpy.run_path(str(target), run_name="__main__")
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 0
    finally:
        sys.argv = old_argv
    return 0

def _length(text: str) -> int:
    try:
        n = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a number")
    if not 12 <= n <= 128:
        raise argparse.ArgumentTypeError("must be between 12 and 128")
    return n

def args_keys(args: argparse.Namespace) -> list[str]:
    return [k for k in (clean(k) for k in args.keys) if k]

def render_json(cols, bits, levels, leaks=None) -> str:
    data = {
        "version": __version__,
        "levels": [
            {
                "name": name,
                "length": n,
                "passwords": [
                    {"row": i + 1, "style": fn.__name__,
                     "value": col[i],
                     "entropy_bits_estimate": round(b[i], 1),
                     "leaked_count": (leaks[li][i] if leaks else None),
                     "security": security_label(b[i])}
                    for i, fn in enumerate(styles)
                ],
            }
            for li, ((name, n, styles), col, b) in enumerate(zip(levels, cols, bits))
        ],
    }
    return json.dumps(data, indent=2)

# main
def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog=APP,
        description="Generate passwords from your own keywords, from easy to remember to fully random.",
    )
    p.add_argument("keys", nargs="*", help="keywords (skips the interactive prompt)")
    p.add_argument("--info", action="store_true", help="show usage guide and exit")
    p.add_argument("--no-delay", action="store_true", help="skip the loading animation")
    p.add_argument("--no-color", action="store_true", help="disable colored output")
    p.add_argument("-V", "--version", action="version", version=f"{APP} {__version__}")
    p.add_argument("--versions", action="store_true", help="list all versions (old -> new) and pick one to run")
    p.add_argument("--length", type=_length, metavar="N", help="one custom level with N characters (12-128)")
    p.add_argument("--check-leaks", action="store_true", help="check passwords against Have I Been Pwned (sends only a 5-char hash prefix)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--json", action="store_true", help="print results as JSON (needs keywords as arguments)")
    g.add_argument("--pick", metavar="CHOICE", help="print only one password, e.g. high3 or h3")
    p.add_argument("--no-ambiguous", action="store_true", help="avoid look-alike characters (l I 1 O 0 o) in generated parts")
    p.add_argument("--passphrase", action="store_true", help="generate random-word passphrases (keywords are not used)")
    p.add_argument("--words", type=int, default=5, metavar="N", help="words per passphrase, 4-10 (default 5)")
    p.add_argument("--sep", default="-", help="word separator (default '-')")
    p.add_argument("--capitalize", action="store_true", help="capitalize each word")
    p.add_argument("--digit", action="store_true", help="append one random digit")
    return p.parse_args()

def run_passphrase(args) -> int:
    if not 4 <= args.words <= 10:
        print("error: --words must be between 4 and 10.", file=sys.stderr)
        return 2
    try:
        words = load_wordlist()
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    rows = [make_passphrase(words, args.words, args.sep, args.capitalize, args.digit)
            for _ in range(ROWS)]
    bits = passphrase_bits(len(words), args.words, args.digit)
    leaks = check_all([rows])[0] if args.check_leaks else None
    if args.json:
        print(json.dumps({"version": __version__, "words": args.words,
                          "entropy_bits_estimate": round(bits, 1),
                          "security": security_label(bits),
                          "passphrases": [
                              {"value": p, "leaked_count": (leaks[i] if leaks else None)}
                              for i, p in enumerate(rows)]}, indent=2))
        return 0

    print(paint("Passphrases", BOLD))
    print(paint("-----------", DIM))
    for i, p in enumerate(rows, 1):
        print(f"{i}. {p}")
    print()
    print(paint(f"~{bits:.0f} bits ({security_label(bits)}), {args.words} words from {len(words)}", DIM))
    if leaks:
        for i, c in enumerate(leaks, 1):
            msg = "unavailable" if c is None else ("not found" if c == 0 else f"seen {c:,}x")
            print(paint(f"{i}. leak check: {msg}", DIM))
    print()
    return 0

def main(args, levels) -> None:
    keys = args_keys(args)
    quiet = args.json or bool(args.pick)
    mode = "args (command line)"
    if not keys:
        mode = "manual (interactive)"
        banner()
        keys = ask_values()
        print()

    if not args.no_delay and not quiet:
        loading(2)

    cs = make_charset(args.no_ambiguous)
    cols = generate(keys, levels, cs)
    bits = estimate_all(keys, levels, cs)
    leaks = check_all(cols) if args.check_leaks else None

    if args.json:
        print(render_json(cols, bits, levels, leaks))
        return
    if args.pick:
        tier, row = parse_choice(args.pick, levels)
        pw = cols[tier][row]
        print(pw)
        if args.check_leaks:
            c = leaks[tier][row]
            msg = "unavailable" if c is None else ("not found" if c == 0 else f"seen {c:,} times")
            print(f"leak check: {msg}", file=sys.stderr)
        return

    result_info(keys, mode)
    if args.no_ambiguous and any(set(k) & AMBIGUOUS for k in keys):
        print(paint("Note: your own keywords were not changed and may contain look-alike characters.", YELLOW))
        print()

    render(cols, levels, bits)
    if leaks:
        render_leaks(leaks, levels)

    if sys.stdin.isatty() and sys.stdout.isatty():
        offer_copy(cols, levels)

def run() -> int:
    args = parse_args()
    init_terminal(args.no_color)

    if args.info:
        show_info()
        return 0
    if args.versions:
        return choose_version()

    levels = custom_levels(args.length) if args.length else default_levels()

    if args.passphrase and args.pick:
        print("error: --pick cannot be used with --passphrase.", file=sys.stderr)
        return 2
    
    if args.passphrase:
        try:
            return run_passphrase(args)
        except (KeyboardInterrupt, EOFError):
            print("\nCancelled.", file=sys.stderr)
            return 130
        
    if args.json or args.pick:
        if not args_keys(args):
            print("error: --json and --pick need keywords as arguments.", file=sys.stderr)
            return 2
        if args.pick and parse_choice(args.pick, levels) is None:
            print("error: --pick format is <level><row>, e.g. high3 or h3.", file=sys.stderr)
            return 2
    try:
        main(args, levels)
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.", file=sys.stderr)
        return 130
    return 0

if __name__ == "__main__":
    sys.exit(run())