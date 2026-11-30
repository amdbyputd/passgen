# Password Generator

![tests](https://github.com/amdbyputd/passgen/actions/workflows/test.yml/badge.svg)
![python](https://img.shields.io/badge/python-3.11%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

> Keyword-based password generator for the terminal. Three strength levels,
> entropy estimates, optional leak check, and random-word passphrases.
> Pure Python standard library, nothing to install.

## Features

- **Three levels** (8 / 16 / 32 characters), from easy to remember to fully random
- **Entropy estimate** per password, with a weak / fair / strong label
- **Leak check** against Have I Been Pwned (`--check-leaks`, only a 5-character hash prefix is sent)
- **Passphrase mode** with the EFF Large Wordlist (hash-verified)
- **Look-alike filter** (`--no-ambiguous`) for passwords you must type by hand
- **Script friendly**: `--json`, `--pick`, proper exit codes
- **No dependencies**, works offline by default

## Supported platforms

| Platform | Status | Notes |
|---|---|---|
| Windows 10/11 (PowerShell, Windows Terminal) | Tested | Clipboard via `clip` |
| Linux (Ubuntu, Debian, Fedora, ...) | Tested in CI | Clipboard needs `xclip`, `xsel`, or `wl-copy` |
| WSL (Ubuntu on Windows) | Supported | Clipboard: install `xclip`, or pipe to `clip.exe` |
| macOS | Tested in CI | Clipboard via `pbcopy` |

CI runs the test suite on Ubuntu, Windows, and macOS with Python 3.11 and 3.13.

## Requirements

- Python 3.11 or newer
- No `pip install` needed

Check your version:

```bash
python3 --version
```

## Quick start

```bash
git clone https://github.com/amdbyputd/passgen.git
cd passgen
python3 passgen.py
```

On Windows use `python passgen.py` (or `py passgen.py`).

Optional: make it a command on Linux/macOS.

```bash
chmod +x passgen.py
sudo ln -s "$PWD/passgen.py" /usr/local/bin/passgen
passgen --version
```

## Usage

```bash
python3 passgen.py                       # interactive
python3 passgen.py hello world           # keywords as arguments
python3 passgen.py hello --length 24     # one custom level (12-128 characters)
python3 passgen.py hello --pick high3    # print a single password only
python3 passgen.py hello --json          # JSON output for scripts
python3 passgen.py hello --check-leaks   # check against Have I Been Pwned
python3 passgen.py hello --no-ambiguous  # avoid look-alike characters (l I 1 O 0 o)
python3 passgen.py --passphrase          # 5 random words
python3 passgen.py --passphrase --words 6 --capitalize --digit
python3 passgen.py --no-color            # disable colors
python3 passgen.py hello --no-delay      # skip the loading animation
python3 passgen.py --info                # usage guide
python3 passgen.py --versions            # list and run older releases
python3 passgen.py --version             # print the version
```

In interactive mode, press Enter on an empty keyword to generate.
After the result, type `<level> <row>` (for example `high 3` or `h3`)
to copy a password to the clipboard.

> **Note:** `--versions` works from a cloned repo, because it reads the
> `release/` folder. Each `release/vX.Y.Z/passgen.py` is a frozen copy of
> that release and is never edited.

### Clipboard on Linux

Install one of these to enable copying:

```bash
sudo apt install xclip        # X11
sudo apt install wl-clipboard # Wayland
```

Without them passgen still works and prints the password; only the copy step is skipped.

## Output

| Level    | Length | Row 1 | Row 2 | Row 3 |
|----------|--------|-------|-------|-------|
| Weak     | 8      | Easy to remember | Leetspeak + symbols | Scrambled |
| Moderate | 16     | Easy to remember | Leetspeak + symbols | Scrambled |
| High     | 32     | Leetspeak + symbols | Scrambled | Fully random |

Each result also shows an estimated entropy in bits with a label
(weak / fair / strong). Keyword characters are counted as known to an
attacker, so the numbers are conservative estimates, not guarantees.

## Security notes

- Rows that contain your keywords are guessable by anyone who knows you.
  For important accounts use **High row 3**, which uses no keywords.
- Random characters come from Python's `secrets` module.
- Store results in a password manager. Never share or commit them.
- Keywords given as arguments stay in your shell history; use interactive
  mode for personal keywords.

### Privacy of `--check-leaks`

`--check-leaks` sends only the first 5 characters of each password's SHA-1
hash to `api.pwnedpasswords.com` (k-anonymity). Passwords and full hashes
never leave your computer. The check is off by default, so passgen works
offline. "Not found" does not guarantee a password is safe.

## Project layout

```
passgen.py                  main program
test_passgen.py             tests
eff_large_wordlist.txt      EFF wordlist for --passphrase
release/vX.Y.Z/             frozen copy of every release (never edited)
VERSION                     current version number
CHANGELOG.md                release notes
release.ps1                 one-command release script
.github/workflows/          CI: tests, release, CodeQL
LICENSE  SECURITY.md
```

## Development

Run the tests:

```bash
python3 -m unittest -v
```

Release a new version (Windows PowerShell):

1. Bump `__version__` in `passgen.py`
2. Add a `## [X.Y.Z] - date` entry to `CHANGELOG.md`
3. Run `.\release.ps1 -DryRun`, then `.\release.ps1`

The script syncs `VERSION`, runs the tests, copies to `release/`, commits,
tags, and pushes. GitHub Actions then creates the Release from the changelog.

## Disclaimer

passgen is a learning project. Passwords built from your own keywords are
only as strong as the keywords are unpredictable. For important accounts,
use the fully random row and a password manager.

## Credits

Passphrase mode uses the
[EFF Large Wordlist](https://www.eff.org/files/2016/07/18/eff_large_wordlist.txt),
licensed under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).

## License

MIT. See [LICENSE](LICENSE).