#!/usr/bin/env python3
"""passgen - generate passwords from your own keywords."""
import argparse
import os
import secrets
import string
import subprocess
import sys
import time
from datetime import datetime

try:
    import msvcrt  # Windows
except ImportError:
    msvcrt = None

try:
    import termios  
    import tty
except ImportError:
    termios = tty = None

__version__ = "1.0.0"
APP = "passgen"

SYM = "!@#$%^&*-_=+?."
POOL = string.ascii_letters + string.digits + SYM
LEET = str.maketrans("aioes", "@103$")
TIERS = [("weak", 8), ("moderate", 16), ("high", 32)]
HINT = "(Enter on an empty keyword to generate, or add more)"

# ---------------------------------------------------------------- color
USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
if USE_COLOR and os.name == "nt":
    os.system("")  # enable ANSI on Windows Terminal / PowerShell

DIM, BOLD, GREEN, CYAN, YELLOW = "2", "1", "32", "36", "33"


def paint(text, code):
    return f"\033[{code}m{text}\033[0m" if USE_COLOR and code else text


# ---------------------------------------------------------------- helpers
def rand(n, pool=POOL):
    return "".join(secrets.choice(pool) for _ in range(n))


def pad(s, n, pool=string.digits):
    """Fill the remaining characters up to length n."""
    return s + rand(n - len(s), pool)


def shuffle(s):
    chars = list(s)
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def clean(text):
    allowed = string.ascii_lowercase + string.digits
    return "".join(ch for ch in text.lower() if ch in allowed)


def copy_to_clipboard(text):
    if os.name != "nt":
        return False
    subprocess.run("clip", input=text.encode("utf-16"), check=True)
    return True

# style
def easy(keys, n):  # LoginKeGith56
    base = "".join(k.capitalize() for k in keys)
    return pad(base[:n - 2], n)

def leet(keys, n):  # L0g1n?K3G1t93?
    body = "".join(k.capitalize() for k in keys).translate(LEET)[:n - 3]
    return pad(rand(1, SYM) + body, n - 1) + rand(1, SYM)

def hard(keys, n):  # scrambled
    base = "".join(keys).translate(LEET)[:n // 2]
    mixed = "".join(ch.upper() if secrets.randbelow(2) else ch for ch in base)
    return shuffle(pad(mixed, n, POOL))

def full_random(keys, n):  # no keywords, every character class guaranteed
    chars = [rand(1, string.ascii_lowercase), rand(1, string.ascii_uppercase),
             rand(1, string.digits), rand(1, SYM)]
    return shuffle("".join(chars) + rand(n - 4))

STYLES = {
    "weak": [easy, leet, hard],
    "moderate": [easy, leet, hard],
    "high": [leet, hard, full_random],
}

# hellper run --info 
def banner():
    script = os.path.basename(sys.argv[0])
    print(paint(f"{APP} v{__version__}  -  password generator", BOLD))
    print(paint("-" * 44, DIM))
    print(paint(f"Run: python {script} --info for guide", DIM))
    print(paint("Copy after result: <weak|moderate|high> <1|2|3>", DIM))
    print(paint("  example high 3 or h3", DIM))
    print()

def show_info():
    line = "-" * 60
    print("Let's generate your password")
    print(line)
    print("Create passwords from your own keywords, from easy to remember to fully random.")
    print()
    print("Usage")
    print("  Press Enter on an empty value to start generating.")
    print("  Value 1 is required; all other values are optional.")
    print("  Missing values are filled with random characters.")
    print()
    print("Strength levels")
    for name, n in TIERS:
        print(f"  {name.capitalize():<10}{n} characters")
    print()
    print("Row styles")
    print("  1   Easy to remember")
    print("  2   Leetspeak + symbols")
    print("  3   Scrambled (High: fully random, no keywords)")
    print()
    print("Security notes")
    print("  - Copy the result and store it in a password manager.")
    print("  - Never share your generated passwords.")
    print("  - After the result, type <level> <row>, e.g. high 3")
    print("  - Short form also works: w1, m2, h3")
    print()

def _getch():
    """Baca satu tombol, lintas OS. Mengembalikan string 1 karakter."""
    if msvcrt:
        return msvcrt.getwch()

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        if ch == "\x1b":  # escape sequence (panah, dll): buang sisanya
            import select
            while select.select([sys.stdin], [], [], 0.01)[0]:
                sys.stdin.read(1)
            return "\x00"
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    return ch

def read_with_placeholder(prompt, hint):
    can_raw = msvcrt or (termios and sys.stdin.isatty())
    if not (can_raw and USE_COLOR):
        return input(prompt)  # fallback: terminal tanpa ANSI / di-pipe

    def show_hint():
        sys.stdout.write(paint(hint, DIM) + f"\033[{len(hint)}D")

    sys.stdout.write(prompt)
    show_hint()
    sys.stdout.flush()

    buf = []
    while True:
        ch = _getch()
        if ch in ("\r", "\n"):                  # Enter
            sys.stdout.write("\033[K\r\n")
            sys.stdout.flush()
            return "".join(buf)
        if ch == "\x03":                        # Ctrl+C
            sys.stdout.write("\r\n")
            raise KeyboardInterrupt
        if ch in ("\x1a", "\x04"):              # Ctrl+Z / Ctrl+D
            sys.stdout.write("\r\n")
            raise EOFError
        if ch in ("\x00", "\xe0"):              # tombol fungsi/panah
            if msvcrt:
                msvcrt.getwch()                 # buang kode lanjutan di Windows
            continue
        if ch in ("\x08", "\x7f"):              # Backspace (Windows / Unix)
            if buf:
                buf.pop()
                sys.stdout.write("\b \b")
                if not buf:
                    show_hint()
        elif ch.isprintable():
            if not buf:
                sys.stdout.write("\033[K")      # ketukan pertama: hint hilang
            buf.append(ch)
            sys.stdout.write(ch)
        sys.stdout.flush()

def ask_values():
    print("Type Keywords")
    print("-------------")
    keys = []
    while True:
        v = clean(read_with_placeholder(f"keyword {len(keys) + 1} -> ", HINT))
        if not v:
            if keys:
                return keys
            print("keyword 1 is required.")
            continue
        keys.append(v)

def loading(seconds=2):
    frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏" if USE_COLOR else "|/-\\"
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

def result_info(keys, mode):
    filled = ", ".join(f'v{i}="{str(len(keys) >= i).lower()}"' for i in (1, 2, 3))
    if len(keys) > 3:
        filled += f" (+{len(keys) - 3} more)"

    rows = [
        ("Status", paint("Ok", GREEN)),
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

def render(cols):
    heads = ["Type"] + [name.capitalize() for name, _ in TIERS]
    widths = [6] + [max(len(name), n) + 3 for name, n in TIERS]

    rows = [heads, ["-" * len(h) for h in heads]]
    for i in range(3):
        rows.append([f"{i + 1}."] + [col[i] for col in cols])

    def fmt(cells, styles):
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
    print(fmt(rows[0], [BOLD] * 4))
    print(fmt(rows[1], [DIM] * 4))
    for r_idx in range(2, 5):
        is_last_row = r_idx == 4
        styles = [DIM, None, None, GREEN if is_last_row else None]
        print(fmt(rows[r_idx], styles))
    print()
    print(paint("Rows 1-2 contain your keywords and are guessable.", YELLOW))
    print(paint("Weak/Moderate row 3 is scrambled but still uses your keywords.", YELLOW))
    print(paint("Only High row 3 is fully random. Use it for important accounts.", YELLOW))
    print()

def offer_copy(cols):
    try:
        choice = input("Copy which one? (e.g. high 3 or h3, Enter to skip) -> ").strip().lower()
    except EOFError:
        return
    if not choice:
        return
    parts = choice.split()
    names = [name for name, _ in TIERS]
    parts = choice.split()
    if len(parts) == 1 and len(parts[0]) == 2:      # bentuk singkat: h3, m1, w2
        parts = [parts[0][0], parts[0][1]]
    # cocokkan huruf awal ke nama kolom
    match = [n for n in names if parts and n.startswith(parts[0])]
    if len(parts) == 2 and len(match) == 1 and parts[1] in ("1", "2", "3"):
        text = cols[names.index(match[0])][int(parts[1]) - 1]
        try:
            ok = copy_to_clipboard(text)
        except (subprocess.SubprocessError, OSError):
            ok = False
        print("Copied to clipboard." if ok else "Clipboard is not available on this system.")
    else:
        print("Invalid choice. Use: <weak|moderate|high> <1|2|3>, e.g. high 3 or h3")
# main
def parse_args():
    p = argparse.ArgumentParser(
        prog=APP,
        description="Generate passwords from your own keywords, from easy to remember to fully random.",
    )
    p.add_argument("keys", nargs="*", help="keywords (skips the interactive prompt)")
    p.add_argument("--info", action="store_true", help="show usage guide and exit")
    p.add_argument("--no-delay", action="store_true", help="skip the loading animation")
    p.add_argument("-V", "--version", action="version", version=f"{APP} {__version__}")
    return p.parse_args()

def main(args):
    keys = [k for k in (clean(k) for k in args.keys) if k]
    mode = "args (command line)"
    if not keys:
        mode = "manual (interactive)"
        banner()
        keys = ask_values()
        print()

    if not args.no_delay:
        loading(2)

    cols = [[fn(keys, n) for fn in STYLES[name]] for name, n in TIERS]
    result_info(keys, mode)
    render(cols)
    offer_copy(cols)

def run():
    args = parse_args()
    if args.info:
        show_info()
        return 0
    try:
        main(args)
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.", file=sys.stderr)
        return 130
    return 0

if __name__ == "__main__":
    sys.exit(run())