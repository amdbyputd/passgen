# passgen (Password Generator)
![tests](https://github.com/amdbyputd/passgen/actions/workflows/test.yml/badge.svg)

A small command-line password generator. You type one or more keywords, and passgen builds passwords from them at three strengths, from easy to remember to fully random. Uses only the Python standard library.

## Requirements
- Python 3.11 or newer (tested on 3.11 and 3.13)
- No `pip install` needed

## Usage
```powershell
python passgen.py                       # interactive
python passgen.py login github          # keywords as arguments
python passgen.py login --length 24     # one custom level (12-128 characters)
python passgen.py login --pick high3    # print a single password only
python passgen.py login --json          # JSON output for scripts
python passgen.py --no-color            # disable colors
python passgen.py hello --no-delay      # skip the loading animation
python passgen.py --info                # usage guide
python passgen.py --versions            # list and run older releases
python passgen.py --version             # print the version
python passgen.py <login> --check-leaks
python passgen.py <user> --no-ambiguous
python passgen.py --passphrase          # 5 random words
python passgen.py --passphrase --words 6 --capitalize --digit
```
In interactive mode, press Enter on an empty keyword to generate.
After the result, type `<level> <row>` (for example `high 3` or `h3`)
to copy a password to the clipboard.

> **Note:** `--versions` works from a cloned repo, because it reads the
> `release/` folder. Each `release/vX.Y.Z/passgen.py` is a frozen copy of
> that release and is never edited.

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

## Project layout
```
passgen.py          active version
test_passgen.py     tests
release/vX.Y.Z/     copy of every released version (never edited)
.github/workflows/test.yml
VERSION             current version number
CHANGELOG.md        release notes
LICENSE
security.md
```
## Tests
```powershell
python -m unittest -v
```
## Releasing a new version
1. Update `__version__` in `passgen.py` and the `VERSION` file
2. Add an entry to `CHANGELOG.md`
3. Copy `passgen.py` to `release\vX.Y.Z\passgen.py`
4. Tag it: `git tag vX.Y.Z`
5. git push --follow-tags

## Disclaimer
passgen is a learning project. Passwords built from your own keywords are
only as strong as the keywords are unpredictable. For important accounts,
use the fully random row and a password manager.

## Privacy of `--check-leaks`
`--check-leaks` sends only the first 5 characters of each password's SHA-1 hash to api.pwnedpasswords.com (k-anonymity). Passwords and full hashes never leave your computer. The check is off by default, so passgen works offline. "Not found" does not guarantee a password is safe.

## Credits
Passphrase mode uses the EFF Large Wordlist
(https://www.eff.org/files/2016/07/18/eff_large_wordlist.txt),
licensed under CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/).

## License
MIT. See [LICENSE](LICENSE).