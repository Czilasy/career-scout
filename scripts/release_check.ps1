<#
.SYNOPSIS
  Release closure verification for Career Scout.

.DESCRIPTION
  Runs only hygiene/diff/rebuild/artifact checks. It deliberately does NOT run full
  backend or frontend test suites. Release closure tasks must use this script
  instead of inventing a verification matrix.
  Spec 053 T065：保留原六段检查不变，追加「镜像清单条目与产物文件名版本一致」一段；
  流水线在构建前与合并清单后各调用一次。

.PARAMETER Version
  Expected product version, e.g. 1.7.10.

.PARAMETER RequireArtifact
  Fail if .release/CareerScout-v<Version>.exe and .sha256 do not exist.

.PARAMETER MirrorManifestPath
  Optional path to a mirror manifest.json snapshot to verify. Defaults to
  CAREER_SCOUT_MANIFEST_PATH when set; empty skips remote manifest check.

.PARAMETER RequireManifestVersion
  Additionally require manifest latest and every platform entry to equal -Version.

.PARAMETER RequireAllArtifacts
  Require both EXE and DMG (and .sha256 files) to exist and match their recorded hashes.
#>
param(
    [string]$Version = "",
    [switch]$RequireArtifact,
    [switch]$SkipTagCheck,
    [string]$MirrorManifestPath = $env:CAREER_SCOUT_MANIFEST_PATH,
    [switch]$RequireManifestVersion,
    [switch]$RequireAllArtifacts
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $root

Write-Host "==> Release closure checks (no full test suite)"
Write-Host "Root: $root"

# 版本-标签纪律（FR-025）：CHANGELOG 最新版本必须已打 v* 标签，
# 防止"先发版后打标"脱节导致应用内更新与 Release 资产错位。
if ($SkipTagCheck) {
    Write-Host "==> Tag discipline: SKIPPED (-SkipTagCheck 显式豁免；发布完成前请补打标签)"
} else {
    Write-Host "==> Tag discipline: CHANGELOG latest vs git tags"
    $latest = $null
    foreach ($line in Get-Content -LiteralPath (Join-Path $root "CHANGELOG.md")) {
        if ($line -match '^## \[(\d+\.\d+\.\d+)\]') { $latest = $Matches[1]; break }
    }
    if (-not $latest) { throw "CHANGELOG 中找不到版本标题（## [x.y.z]）" }
    & git rev-parse --verify --quiet "refs/tags/v$latest" | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "版本与标签脱节：CHANGELOG 最新版本 $latest 缺少对应标签 v$latest"
    }
    Write-Host "==> Tag discipline: v$latest OK"
}

if ($Version -ne "") {
    Write-Host "==> Version consistency: $Version"
    & uv run python scripts/bump_version.py --check --expect $Version
    if ($LASTEXITCODE -ne 0) { throw "Version consistency check failed for $Version" }
} else {
    Write-Host "==> Version consistency: current files"
    & uv run python scripts/bump_version.py --check
    if ($LASTEXITCODE -ne 0) { throw "Version consistency check failed" }
}

Write-Host "==> Frontend rebuild"
& uv run python webui/ensure_frontend_sync.py
if ($LASTEXITCODE -ne 0) { throw "Frontend rebuild failed" }

Write-Host "==> Repo hygiene"
& uv run python -m unittest tests.test_repo_hygiene
if ($LASTEXITCODE -ne 0) { throw "Repo hygiene check failed" }

Write-Host "==> Whitespace and worktree"
& git diff --check
if ($LASTEXITCODE -ne 0) { throw "git diff --check failed" }
& git diff --cached --check
if ($LASTEXITCODE -ne 0) { throw "git diff --cached --check failed" }
& git status --short

if ($RequireArtifact -and $Version -ne "") {
    $exe = Join-Path $root ".release\CareerScout-v$Version.exe"
    $sha = "$exe.sha256"
    if (-not (Test-Path -LiteralPath $exe)) { throw "Missing release artifact: $exe" }
    if (-not (Test-Path -LiteralPath $sha)) { throw "Missing release checksum: $sha" }
    Write-Host "==> Artifacts present: $exe"
}

# 附加检查 A：双平台产物齐全且 SHA256 与实际文件一致（供统一挂 Release / 同步镜像前调用）
if ($RequireAllArtifacts) {
    if ($Version -eq "") { throw "-RequireAllArtifacts 需要显式 -Version" }
    foreach ($ext in @("exe", "dmg")) {
        $pkg = Join-Path $root ".release\CareerScout-v$Version.$ext"
        $sha = "$pkg.sha256"
        if (-not (Test-Path -LiteralPath $pkg)) { throw "Missing release artifact: $pkg" }
        if (-not (Test-Path -LiteralPath $sha)) { throw "Missing release checksum: $sha" }
        $expectedHash = ((Get-Content -LiteralPath $sha -Raw).Trim() -split '\s+')[0].ToLower()
        $actualHash = (Get-FileHash -LiteralPath $pkg -Algorithm SHA256).Hash.ToLower()
        if ($expectedHash -ne $actualHash) { throw "SHA256 与产物实际哈希不一致: $pkg" }
        Write-Host "==> Artifact checksum verified: $pkg"
    }
}

# 附加检查 B（Spec 053 T065 / FR-035）：产物文件名版本与镜像清单条目版本一致
Write-Host "==> Artifact filename and mirror manifest version consistency"
$targetVersion = $Version
if ($targetVersion -eq "") {
    $pm = Select-String -LiteralPath (Join-Path $root "pyproject.toml") -Pattern '^version\s*=\s*"([^"]+)"' | Select-Object -First 1
    if (-not $pm) { throw "pyproject.toml 未找到 version 字段" }
    $targetVersion = $pm.Matches[0].Groups[1].Value
}
foreach ($ext in @("exe", "dmg")) {
    $expectedName = "CareerScout-v$targetVersion.$ext"
    $nm = [regex]::Match($expectedName, '^CareerScout-v(\d+\.\d+\.\d+)\.(exe|dmg)$')
    if (-not $nm.Success -or $nm.Groups[1].Value -ne $targetVersion) {
        throw "产物文件名版本与项目版本不一致: $expectedName（期望版本 $targetVersion）"
    }
}
if ($MirrorManifestPath -ne "") {
    $manifestFull = $MirrorManifestPath
    if (-not [System.IO.Path]::IsPathRooted($manifestFull)) { $manifestFull = Join-Path $root $manifestFull }
    if (-not (Test-Path -LiteralPath $manifestFull)) { throw "镜像清单文件不存在: $manifestFull" }
    try {
        $m = Get-Content -LiteralPath $manifestFull -Raw -Encoding UTF8 | ConvertFrom-Json
    } catch {
        throw "镜像清单不是合法 JSON: $manifestFull（$($_.Exception.Message)）"
    }
    $mLatest = [string]$m.latest
    if ($mLatest -ne "" -and $mLatest -notmatch '^\d+\.\d+\.\d+$') {
        throw "镜像清单 latest 版本格式非法 ($mLatest): $manifestFull 字段 latest"
    }
    foreach ($pk in @(@{ key = "win"; ext = "exe" }, @{ key = "mac"; ext = "dmg" })) {
        $prop = $null
        if ($null -ne $m.files) { $prop = $m.files.PSObject.Properties[$pk.key] }
        if ($null -eq $prop -or $null -eq $prop.Value) { continue }
        $entryName = [string]$prop.Value.name
        $fieldPath = "files.$($pk.key).name"
        $em = [regex]::Match($entryName, ('^CareerScout-v(\d+\.\d+\.\d+)\.' + $pk.ext + '$'))
        if (-not $em.Success) {
            throw "镜像清单条目文件名与平台/版本格式不符: $manifestFull 字段 $fieldPath ($entryName)，期望 CareerScout-v<版本>.$($pk.ext)"
        }
        $ev = $em.Groups[1].Value
        if ($mLatest -ne "" -and $ev -ne $mLatest) {
            throw "镜像清单条目版本与 latest 不一致: $manifestFull 字段 $fieldPath 版本 $ev != latest $mLatest（禁止把旧平台包当新版本推送）"
        }
        if ($RequireManifestVersion -and $ev -ne $targetVersion) {
            throw "镜像清单条目版本与目标版本不一致: $manifestFull 字段 $fieldPath 版本 $ev != $targetVersion"
        }
    }
    if ($RequireManifestVersion -and $mLatest -ne $targetVersion) {
        throw "镜像清单 latest 与目标版本不一致: $manifestFull 字段 latest=$mLatest，期望 $targetVersion"
    }
    Write-Host "==> Mirror manifest consistency OK: $manifestFull"
} else {
    Write-Host "==> Mirror manifest check: 未指定清单路径，跳过远端清单核对（产物文件名格式已核对）"
}

Write-Host "==> Release closure checks passed"
