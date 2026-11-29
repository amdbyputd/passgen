# passgen (Password Generator)
A small command-line password generator. You type up to any number of
keywords, and passgen builds passwords from them at three strengths, from
easy to remember to fully random. Uses only the Python standard library.

## Requirements
- Python 3.9 or newer
- No `pip install` needed

## Usage
```powershell
python passgen.py                    # interactive
python passgen.py login github       # keywords as arguments
python passgen.py hello --no-delay   # skip the loading animation
python passgen.py --info             # usage guide
python passgen.py --versions         # list and run older releases
python passgen.py --version          # print the version
```
In interactive mode, press Enter on an empty keyword to generate.
After the result, type `<level> <row>` (for example `high 3` or `h3`)
to copy a password to the clipboard.

## Output
| Level    | Length | Row 1 | Row 2 | Row 3 |
|----------|--------|-------|-------|-------|
| Weak     | 8      | Easy to remember | Leetspeak + symbols | Scrambled |
| Moderate | 16     | Easy to remember | Leetspeak + symbols | Scrambled |
| High     | 32     | Leetspeak + symbols | Scrambled | Fully random |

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
VERSION             current version number
CHANGELOG.md        release notes
test_passgen.py     tests
release/vX.Y.Z/     copy of every released version (never edited)
```
## Tests
```powershell
python -m unittest -v
![tests](https://github.com/amdbyputd/passgen/actions/workflows/test.yml/badge.svg)
```
## Releasing a new version
1. Update `__version__` in `passgen.py` and the `VERSION` file
2. Add an entry to `CHANGELOG.md`
3. Copy `passgen.py` to `release\vX.Y.Z\passgen.py`
4. Tag it: `git tag vX.Y.Z`

## Disclaimer
passgen is a learning project. Passwords built from your own keywords are
only as strong as the keywords are unpredictable. For important accounts,
use the fully random row and a password manager.

## License
MIT. See [LICENSE](LICENSE).