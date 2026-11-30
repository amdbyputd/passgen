#Requires -Version 5.1
param(
    [switch]$NoPush,   # commit + tag saja, tanpa push
    [switch]$DryRun    # hanya cek, tidak mengubah apa pun
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Fail($msg) { Write-Host "ERROR: $msg" -ForegroundColor Red; exit 1 }
function Step($msg) { Write-Host "==> $msg" -ForegroundColor Cyan }


# 1. versi dari kode
$m = Select-String -Path passgen.py -Pattern '^__version__\s*=\s*"(\d+\.\d+\.\d+)"'
if (-not $m) { Fail "__version__ not found in passgen.py" }
$ver = $m.Matches[0].Groups[1].Value
$tag = "v$ver"
Step "Releasing $tag"

# 2. git harus bersih selain file yang memang akan dirilis
if (-not (git rev-parse --is-inside-work-tree 2>$null)) { Fail "not a git repository" }
$top = (git rev-parse --show-toplevel) -replace '/', '\'
if ((Resolve-Path $top).Path -ne (Resolve-Path $PSScriptRoot).Path) {
    Fail "git root is $top, expected $PSScriptRoot (git add -A would include other projects)"
}
if (git tag --list $tag) { Fail "tag $tag already exists (bump __version__ first)" }
if (Test-Path "release\$tag") { Fail "release\$tag already exists" }

# 3. changelog
if (-not (Select-String -Path CHANGELOG.md -Pattern "^## \[$([regex]::Escape($ver))\]" -Quiet)) {
    Fail "CHANGELOG.md has no entry for [$ver]"
}

# 4. tes
Step "Running tests"
Set-Content -Path VERSION -Value $ver -NoNewline:$false
python -m unittest
if ($LASTEXITCODE -ne 0) { Fail "tests failed" }

if ($DryRun) { Write-Host "Dry run OK: $tag is ready to release." -ForegroundColor Green; exit 0 }

# 5. salin ke release/
Step "Copying to release\$tag"
New-Item -ItemType Directory -Path "release\$tag" | Out-Null
Copy-Item passgen.py "release\$tag\passgen.py"

# 6. commit
Step "Committing"
git add -A
git diff --cached --quiet
if ($LASTEXITCODE -ne 0) {
    git commit -m "release: passgen $tag"
    if ($LASTEXITCODE -ne 0) { Fail "git commit failed" }
} else {
    Write-Host "Nothing new to commit; tagging the current commit." -ForegroundColor Yellow
}

# 7. sync dengan remote (setelah commit, supaya rebase bersih)
if (-not $NoPush) {
    Step "Syncing with remote"
    git pull --rebase
    if ($LASTEXITCODE -ne 0) { Fail "git pull --rebase failed; resolve it, then run: git tag -f $tag; git push --follow-tags" }
}

# 8. tag SETELAH rebase, supaya menunjuk ke commit final
git tag $tag
if ($LASTEXITCODE -ne 0) { Fail "git tag failed" }

if ($NoPush) { Write-Host "Done (not pushed). Run: git push --follow-tags" -ForegroundColor Yellow; exit 0 }

Step "Pushing"
git push origin main
if ($LASTEXITCODE -ne 0) { Fail "git push (branch) failed" }
git push origin $tag
if ($LASTEXITCODE -ne 0) { Fail "git push (tag) failed" }

Write-Host "Released $tag" -ForegroundColor Green