# Changelog
All notable changes to passgen are listed here, newest first.
Older versions are kept in `release/vX.Y.Z/`.

## [1.6.2] - 2026-11-30
### Fixed
- Interactive input no longer loops forever when stdin is closed (Linux/macOS)
- The copy prompt is skipped when input or output is not a terminal
- `--check-leaks` stops after the first failed request instead of waiting on every password
- Malformed or truncated Have I Been Pwned responses no longer raise errors
- Clipboard fallback for WSL (`clip.exe`)

### Changed
- Documented why SHA-1 is used for the leak check

## [1.6.1] - 2026-11-30
### Changed
- Document why SHA-1 is used for the Have I Been Pwned check
- Test workflow token restricted to read-only

## [1.6.0] - 2026-11-30
### Added
- `--passphrase` mode: random-word passphrases from the EFF Large Wordlist (hash-verified), with `--words`, `--sep`, `--capitalize`, `--digit`, `--json`, and `--check-leaks` support

## [1.5.0] - 2026-11-30
### Added
- `--no-ambiguous`: avoid look-alike characters (l I 1 O 0 o) in generated parts; leetspeak maps only a, e, s in this mode

## [1.4.3] - 2026-11-30
### Changed
- Releases are now created automatically by GitHub Actions from this changelog
- File names normalized to `CHANGELOG.md` and `README.md`

## [1.4.2] - 2026-11-30
### Changed
- `release.ps1` pushes the branch and tag explicitly, so tags always reach GitHub
- Removed a duplicate `parse_choice` definition

## [1.4.1] - 2026-11-30
### Changed
- `release.ps1` tolerates "nothing to commit" and checks the git root
- README documents `--check-leaks` and its privacy model
### Added
- End-to-end tests for `--pick` and `--json`

## [1.4.0] - 2026-11-30
### Added
- `--check-leaks`: check passwords against Have I Been Pwned (only a 5-character SHA-1 prefix is sent)
- `leaked_count` field in JSON output

## [1.3.2] - 2026-11-30
### Added
- `release.ps1` to automate releases (syncs VERSION, runs tests, copies to release/, tags, pushes)

### Changed
- README: fixed badge, updated Python versions and features

## [1.3.1] - 2026-11-29
### Fixed
- `--versions` no longer lists release folders newer than the running version

## [1.2.1] - 2026-11-29
### Changed
- Levels are passed as parameters instead of mutating global state
### Fixed
- Prompt hint and error message follow the active level names (`--length` mode)
- CI workflow folder name and tested Python versions

## [1.2.0] - 2026-11-29
### Added
- Estimated entropy (bits) per password
- `--length N` for one custom level (12-128 characters)
- `--json` output for scripts
- `--pick high3` prints a single password only

### Changed
- `parse_choice` also accepts `high3`

## [1.1.0] - 2026-11-29
### Added
- `--versions` menu to list and run older releases (old -> new)
- `--no-color` option and `NO_COLOR` support
- Cross-platform clipboard (Windows, macOS, Linux)
- `Result information` block with a warning for very short keywords
- Placeholder hint on the keyword prompt that disappears on the first keystroke
- Type hints and a length safety check on every generated password

### Changed
- Terminal input uses cbreak mode once per line on Unix
- Padding now uses up to 4 digits, then letters and digits
- "value" renamed to "keyword" across the UI
- Only letters and digits are accepted (and shown) while typing keywords

### Fixed
- Loading animation no longer runs when output is piped
- Spinner falls back to ASCII on non-UTF-8 consoles

## [1.0.0] - 2026-11-29
### Added
- Three strength levels: Weak (8), Moderate (16), High (32)
- Three styles per level: easy, leetspeak, scrambled (High row 3 fully random)
- Interactive and command-line keyword input
- `--info`, `--version`, `--no-delay`
- Copy to clipboard (Windows)