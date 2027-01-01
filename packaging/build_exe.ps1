<#
.SYNOPSIS
  Career Scout EXE 构建脚本（spec003 tasks006 T043；Spec 053 T062 云端对齐）。

.DESCRIPTION
  前置断言 Windows 平台、自动补齐打包依赖、现场构建前端，调用 PyInstaller 按
  packaging/career_scout.spec 构建 onefile EXE，产物重命名为 .release/CareerScout-v{version}.exe。
  任一步失败非零退出；成功输出产物绝对路径。全程无交互输入、无提权、无签名证书依赖。
  更新镜像地址从环境变量 CAREER_SCOUT_MIRROR_HOST（或 MIRROR_HOST）注入，未设置时跳过不报错。

  在项目根目录执行：pwsh packaging/build_exe.ps1
#>

param(
    [switch]$Force
)
$ErrorActionPreference = 'Stop'

# 项目根（脚本在 packaging/ 下，父目录即项目根）
$ScriptDir = Split-Path -Parent $PSCommandPath
$ProjectRoot = Split-Path -Parent $ScriptDir
Set-Location -Path $ProjectRoot

# ---------------------------------------------------------------------------
# 0. 平台前置断言（FR-036/FR-038：对齐 build_dmg.sh 的 Darwin 断言）
# ---------------------------------------------------------------------------
$isWindowsHost = ($env:OS -eq 'Windows_NT') -or ($null -ne $IsWindows -and $IsWindows)
if (-not $isWindowsHost) {
    Write-Error 'build_exe.ps1 仅支持在 Windows 上构建 EXE（PyInstaller 不支持跨平台编译）'
    exit 1
}

# ---------------------------------------------------------------------------
# 1. 从 pyproject.toml 读版本
# ---------------------------------------------------------------------------
$versionMatch = Select-String -Path 'pyproject.toml' -Pattern '^version\s*=\s*"([^"]+)"' | Select-Object -First 1
if (-not $versionMatch) {
    Write-Error 'pyproject.toml 未找到 version 字段'
    exit 1
}
$version = $versionMatch.Matches[0].Groups[1].Value
Write-Host "Career Scout 版本：$version"

# ---------------------------------------------------------------------------
# 2. 前端构建（FR-016：产物不入库，发布前始终用最新源码现场构建）
# ---------------------------------------------------------------------------
Write-Host '使用最新源码构建前端（产物不入库，发布前现场构建）...'
Push-Location 'webui'
try {
    if (-not (Test-Path 'node_modules')) {
        Write-Host '> npm ci'
        & npm ci
        if ($LASTEXITCODE -ne 0) { Write-Error 'npm ci 失败'; exit $LASTEXITCODE }
    }
    Write-Host '> npm run build'
    & npm run build
    if ($LASTEXITCODE -ne 0) { Write-Error 'npm run build 失败'; exit $LASTEXITCODE }
}
finally {
    Pop-Location
}
if (-not (Test-Path 'webui/dist/index.html')) {
    Write-Error '前端构建后仍无 webui/dist/index.html'
    exit 1
}

# ---------------------------------------------------------------------------
# 3. 打包依赖校验（FR-036/FR-038：缺失自动安装，对齐 build_dmg.sh:54-57）
# ---------------------------------------------------------------------------
& uv run python -c 'import PyInstaller, webview' 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host '打包依赖缺失，自动安装：pyinstaller pywebview'
    & uv pip install pyinstaller pywebview
    if ($LASTEXITCODE -ne 0) {
        Write-Error '打包依赖自动安装失败，请手动执行：uv pip install pyinstaller pywebview'
        exit $LASTEXITCODE
    }
    & uv run python -c 'import PyInstaller, webview'
    if ($LASTEXITCODE -ne 0) {
        Write-Error '打包依赖安装后仍不可导入（pyinstaller / pywebview）'
        exit $LASTEXITCODE
    }
}

# ---------------------------------------------------------------------------
# 3.5 从环境变量注入更新镜像地址（FR-037：不写死地址；不设则跳过且不报错；
#     mirror_host.txt 不入 git，构建结束在 finally 恢复原状）
# ---------------------------------------------------------------------------
$mirrorHostPath = Join-Path $ProjectRoot 'webui\mirror_host.txt'
$mirrorHost = ''
if (-not [string]::IsNullOrWhiteSpace($env:CAREER_SCOUT_MIRROR_HOST)) {
    $mirrorHost = $env:CAREER_SCOUT_MIRROR_HOST.Trim()
} elseif (-not [string]::IsNullOrWhiteSpace($env:MIRROR_HOST)) {
    $mirrorHost = $env:MIRROR_HOST.Trim()
}
$mirrorExisted = Test-Path -LiteralPath $mirrorHostPath
$mirrorPrior = if ($mirrorExisted) { ,([System.IO.File]::ReadAllBytes($mirrorHostPath)) } else { $null }
$mirrorWritten = $false
if ($mirrorHost -ne '') {
    [System.IO.File]::WriteAllBytes($mirrorHostPath, [System.Text.Encoding]::ASCII.GetBytes($mirrorHost))
    $mirrorWritten = $true
    Write-Host "已从环境变量注入更新镜像地址（长度 $($mirrorHost.Length)）"
} else {
    Write-Host '未设置 CAREER_SCOUT_MIRROR_HOST / MIRROR_HOST：跳过镜像地址注入'
}

$pyiWork = Join-Path $env:TEMP ("career-scout-pyi-" + [guid]::NewGuid().ToString("N"))
$failedMessage = $null
try {
    # 在唯一临时目录作为工作目录执行：避免仓库根 packaging/ 包干扰；与 build_dmg.sh
    # 统一为 uv run --project <根> --no-sync python -m PyInstaller（spec 内路径全为绝对路径）。
    New-Item -ItemType Directory -Path $pyiWork -Force | Out-Null
    Write-Host '> uv run --no-sync python -m PyInstaller packaging/career_scout.spec --noconfirm (workpath: TEMP)'
    Push-Location $pyiWork
    try {
        & uv run --project $ProjectRoot --no-sync python -m PyInstaller (Join-Path $ProjectRoot 'packaging\career_scout.spec') --noconfirm `
            --distpath (Join-Path $ProjectRoot 'dist') --workpath (Join-Path $pyiWork 'build')
        if ($LASTEXITCODE -ne 0) { throw "PyInstaller 构建失败（退出码 $LASTEXITCODE）" }
    }
    finally {
        Pop-Location
    }

    if (-not (Test-Path 'dist/CareerScout.exe')) {
        throw '构建完成但未找到 dist/CareerScout.exe'
    }

    # 产物重命名到 .release/（避免与 webui/dist 混淆）
    if (-not (Test-Path '.release')) {
        New-Item -ItemType Directory -Path '.release' | Out-Null
    }
    $releaseName = "CareerScout-v$version.exe"
    $releasePath = Join-Path $ProjectRoot ".release\$releaseName"
    if ((Test-Path -LiteralPath $releasePath) -and -not $Force) {
        throw "已存在同名产物 $releasePath；版本未提升时禁止覆盖，请先升版本或传 -Force"
    }
    Move-Item -Path 'dist/CareerScout.exe' -Destination $releasePath -Force

    # 生成 SHA256 校验文件（应用内更新强制依赖；随 Release 一起上传）
    $hash = (Get-FileHash $releasePath -Algorithm SHA256).Hash.ToLower()
    $shaPath = "$releasePath.sha256"
    Set-Content -Path $shaPath -Value "$hash  $releaseName" -Encoding ascii -NoNewline
    Write-Host "SHA256：$hash"
}
catch {
    $failedMessage = $_.Exception.Message
}
finally {
    # 清理 PyInstaller 中间目录（build/ 与 dist/ 均已被 .gitignore 忽略）
    if (Test-Path 'dist') {
        Remove-Item -Recurse -Force 'dist' -ErrorAction SilentlyContinue
    }
    if (Test-Path 'build') {
        Remove-Item -Recurse -Force 'build' -ErrorAction SilentlyContinue
    }
    if (Test-Path $pyiWork) {
        Remove-Item -Recurse -Force $pyiWork -ErrorAction SilentlyContinue
    }
    # 恢复临时注入前的 mirror_host.txt 状态（原本没有则删除，原本有才原样恢复）
    if ($mirrorWritten) {
        if ($mirrorExisted) {
            [System.IO.File]::WriteAllBytes($mirrorHostPath, [byte[]]@($mirrorPrior))
        } elseif (Test-Path -LiteralPath $mirrorHostPath) {
            Remove-Item -LiteralPath $mirrorHostPath -Force -ErrorAction SilentlyContinue
        }
    }
}

if ($failedMessage) {
    Write-Error $failedMessage
    exit 1
}
Write-Host "构建成功：$releasePath"
Write-Output $releasePath
