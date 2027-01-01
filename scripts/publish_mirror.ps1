<#
.SYNOPSIS
  发布安装包到自建更新镜像（国内可达静态分发）。

.DESCRIPTION
  把 .release/ 内指定版本的 EXE/DMG 及 .sha256 上传到镜像服务器：先上传全部文件并逐个
  远程核对 SHA256，全部一致后，在服务端单进程内用自包含 Python 脚本合并所有目标平台条目
  并以临时文件 os.replace 一次原子替换 <RemoteDir>/manifest.json，不依赖服务器预置的任何
  .py 脚本内部函数，杜绝 win 先更新 mac 未更新的半套 latest 窗口（US6 #5 / FR-034）。
  参数与流水线环境变量双兼容（FR-034：同一主机、同一清单、按平台键分条目）：
    -Host_     / MIRROR_HOST
    -User      / MIRROR_USER
    -RemoteDir / MIRROR_PATH（默认 /var/www/career-scout，须为远端 Nginx 站点根目录）
    -KeyPath   / MIRROR_KEY_PATH / MIRROR_SSH_KEY（私钥内容写入临时文件，用后删除）
    MIRROR_KNOWN_HOSTS（已知主机公钥，提供后强制 StrictHostKeyChecking=yes）
  远端前置：MIRROR_USER 对 RemoteDir 有写权限，且远端已安装 python3 与 sha256sum。
  -RequireAllPlatforms（或 MIRROR_REQUIRE_ALL_PLATFORMS=1）：要求 EXE 与 DMG 同时存在，
  供双平台发布流水线使用；本地单独发 Windows 包不传该开关即可沿用原行为。
  用法：pwsh scripts/publish_mirror.ps1 -Version 1.8.2 -Host_ <镜像地址> -User <部署账号>
#>
param(
    [string]$Version = "",
    [string]$Host_ = "",
    [string]$User = "",
    [string]$KeyPath = "",
    [string]$RemoteDir = "",
    [switch]$RequireAllPlatforms
)
$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$releaseDir = Join-Path $ProjectRoot '.release'

if ($Version -eq "") { $Version = $env:MIRROR_RELEASE_VERSION }
if ($Version -eq "") {
    $vm = Select-String -Path (Join-Path $ProjectRoot 'pyproject.toml') -Pattern '^version\s*=\s*"([^"]+)"' | Select-Object -First 1
    if (-not $vm) { Write-Error '未指定 -Version 且 pyproject.toml 无 version 字段'; exit 1 }
    $Version = $vm.Matches[0].Groups[1].Value
}
if ($Host_ -eq "") { $Host_ = $env:MIRROR_HOST }
if ($User -eq "") { $User = $env:MIRROR_USER }
if ($RemoteDir -eq "") { $RemoteDir = $env:MIRROR_PATH }
if ($RemoteDir -eq "") { $RemoteDir = '/var/www/career-scout' }
$requireAll = $RequireAllPlatforms -or ($env:MIRROR_REQUIRE_ALL_PLATFORMS -eq '1')
if (-not $Host_ -or -not $User) {
    Write-Error '缺少镜像主机或账号：请传 -Host_/-User 或设置环境变量 MIRROR_HOST/MIRROR_USER'
    exit 1
}

$tempFiles = @()
try {
    # 解析 SSH 私钥与 known_hosts（UTF-8 无 BOM 写入临时文件，finally 必清理）
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    $keyToUse = $KeyPath
    if ($keyToUse -eq "") { $keyToUse = $env:MIRROR_KEY_PATH }
    if ($env:MIRROR_SSH_KEY) {
        $tmpKey = Join-Path ([System.IO.Path]::GetTempPath()) ("cs-mirror-key-" + [guid]::NewGuid().ToString("N"))
        [System.IO.File]::WriteAllText($tmpKey, $env:MIRROR_SSH_KEY.TrimEnd() + "`n", $utf8NoBom)
        if ($env:OS -ne 'Windows_NT') { & chmod 600 $tmpKey }
        $tempFiles += $tmpKey
        $keyToUse = $tmpKey
    } elseif ($keyToUse -eq "") {
        $homeDir = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
        $candidate = Join-Path $homeDir '.ssh\career_scout_server'
        $deployCandidate = Join-Path $homeDir '.ssh\mirror_deploy'
        if (Test-Path -LiteralPath $candidate) { $keyToUse = $candidate }
        elseif (Test-Path -LiteralPath $deployCandidate) { $keyToUse = $deployCandidate }
    }

    $sshOpts = @('-oConnectTimeout=15')
    if ($requireAll -or $env:MIRROR_SSH_KEY -or $env:MIRROR_KNOWN_HOSTS) {
        $sshOpts += '-oBatchMode=yes'
    }
    if ($env:MIRROR_KNOWN_HOSTS) {
        $tmpKh = Join-Path ([System.IO.Path]::GetTempPath()) ("cs-mirror-kh-" + [guid]::NewGuid().ToString("N"))
        [System.IO.File]::WriteAllText($tmpKh, $env:MIRROR_KNOWN_HOSTS.TrimEnd() + "`n", $utf8NoBom)
        $tempFiles += $tmpKh
        $sshOpts += '-oStrictHostKeyChecking=yes'
        $sshOpts += "-oUserKnownHostsFile=$tmpKh"
    }
    $keyArgs = @()
    if ($keyToUse) { $keyArgs = @('-i', $keyToUse) }
    # 跨境链路可能单流限速且偶发静默断流：保活探针让死连接在数分钟内报错以便续传重试，而非无限挂起
    $sshOpts += '-oServerAliveInterval=30'
    $sshOpts += '-oServerAliveCountMax=6'

    $uploads = @()
    $entries = @()
    foreach ($platform in @(
        @{ key = 'win'; pattern = "CareerScout-v$Version.exe" },
        @{ key = 'mac'; pattern = "CareerScout-v$Version.dmg" })) {
        $pkg = Join-Path $releaseDir $platform.pattern
        if (-not (Test-Path -LiteralPath $pkg)) {
            if ($requireAll -or $platform.key -eq 'win') {
                Write-Error "找不到 $pkg（当前要求平台齐全后才能更新镜像清单）"
                exit 1
            }
            Write-Host "跳过 $($platform.key)：本地无 $pkg"
            continue
        }
        $uploads += $pkg
        $shaFile = "$pkg.sha256"
        if (Test-Path -LiteralPath $shaFile) { $uploads += $shaFile }
        $entries += @{
            platform = $platform.key
            name     = Split-Path $pkg -Leaf
            sha256   = (Get-FileHash $pkg -Algorithm SHA256).Hash.ToLower()
            size     = (Get-Item -LiteralPath $pkg).Length
        }
    }
    if (-not $entries) { Write-Error '没有任何可上传的安装包，中止'; exit 1 }

    $summaryLines = & uv run python (Join-Path $ProjectRoot 'scripts/release_summary.py') --version $Version
    if ($LASTEXITCODE -ne 0) { Write-Error '无法从 CHANGELOG 生成版本更新摘要'; exit 1 }
    $summaryJson = ($summaryLines -join "`n").Trim()
    try {
        $summary = $summaryJson | ConvertFrom-Json
        if ($summary.version -ne $Version -or @($summary.release_items).Count -lt 3 -or @($summary.release_items).Count -gt 8) {
            throw '摘要版本或条目数不符合要求'
        }
    } catch {
        Write-Error "版本更新摘要无效：$($_.Exception.Message)"
        exit 1
    }
    $summaryBase64 = [Convert]::ToBase64String(
        [Text.Encoding]::UTF8.GetBytes($summaryJson)
    )

    # 跨境单流 scp 易受单连接限速且重传从零开始：优先并行 rsync 断点续传（--partial --inplace），
    # 失败的文件自动多轮续传重试；远端无 rsync 时回退 scp 有限重试。传完仍逐个核对 SHA256 后才原子写清单。
    $dest = "${User}@${Host_}:$RemoteDir/"
    $pkgUploads = @($uploads | Where-Object { $_ -notlike '*.sha256' })
    $smallUploads = @($uploads | Where-Object { $_ -like '*.sha256' })

    $probeOut = & ssh @sshOpts @keyArgs "${User}@${Host_}" "command -v rsync" 2>$null
    $hasRemoteRsync = ($LASTEXITCODE -eq 0 -and -not [string]::IsNullOrWhiteSpace(($probeOut | Out-String)))
    $localRsyncCmd = Get-Command rsync -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $rsyncExe = if ($localRsyncCmd) { $localRsyncCmd.Source } else { '' }
    $sshCmdStr = 'ssh ' + (($sshOpts + $keyArgs | ForEach-Object { "'" + ($_ -replace "'", "'\''") + "'" }) -join ' ')

    function Invoke-SeqPkgUpload {
        param([array]$Files)
        foreach ($pkg in $Files) {
            $okOne = $false
            for ($tryN = 1; $tryN -le 4 -and -not $okOne; $tryN++) {
                if ($hasRemoteRsync -and $rsyncExe -ne '') {
                    & rsync @('-a', '--partial', '--inplace', '--timeout=120', '-e', $sshCmdStr, $pkg, $dest)
                } else {
                    & scp @sshOpts @keyArgs $pkg $dest
                }
                if ($LASTEXITCODE -eq 0) { $okOne = $true } else { Start-Sleep -Seconds 5 }
            }
            if (-not $okOne) { Write-Error "安装包上传失败：$pkg"; exit 1 }
        }
    }

    $parallelStarted = $false
    if ($hasRemoteRsync -and $rsyncExe -ne '' -and $rsyncExe -notmatch '\.(cmd|bat)$') {
        $procs = @()
        try {
            foreach ($pkg in $pkgUploads) {
                $rsArgs = @('-a', '--partial', '--inplace', '--timeout=120', '-e', $sshCmdStr, $pkg, $dest)
                $psi = [System.Diagnostics.ProcessStartInfo]::new()
                $psi.FileName = $rsyncExe
                $psi.UseShellExecute = $false
                foreach ($a in $rsArgs) { $psi.ArgumentList.Add($a) }
                $procs += @{ proc = [System.Diagnostics.Process]::Start($psi); file = $pkg; args = $rsArgs }
            }
            $parallelStarted = $true
            foreach ($p in $procs) { $p['proc'].WaitForExit() }
            foreach ($p in $procs) {
                if ($p['proc'].ExitCode -ne 0) {
                    Invoke-SeqPkgUpload -Files @($p['file'])
                }
            }
        } catch {
            foreach ($p in $procs) {
                if ($p['proc'] -and -not $p['proc'].HasExited) { try { $p['proc'].Kill() } catch {} }
            }
            Write-Warning "并行上传启动异常，转顺序断点续传/重试：$($_.Exception.Message)"
            $parallelStarted = $false
        }
    }
    if (-not $parallelStarted) {
        Invoke-SeqPkgUpload -Files $pkgUploads
    }

    foreach ($sf in $smallUploads) {
        & scp @sshOpts @keyArgs $sf $dest
        if ($LASTEXITCODE -ne 0) { Write-Error "校验文件上传失败：$sf"; exit 1 }
    }

    # 先全部远程校验 SHA256，全部通过后再单次原子更新 manifest（防半截文件/错包写入清单）
    foreach ($e in $entries) {
        $remoteOut = & ssh @sshOpts @keyArgs "${User}@${Host_}" "sha256sum '$RemoteDir/$($e.name)'"
        if ($LASTEXITCODE -ne 0) { Write-Error "远程 sha256sum 失败（$($e.name)），不更新 manifest"; exit 1 }
        $remoteSha = ($remoteOut | Out-String).Trim().Split(' ')[0].ToLower()
        if ($remoteSha -ne $e.sha256) {
            Write-Error "远程哈希不一致（$($e.name): $remoteSha != $($e.sha256)），不更新 manifest"
            exit 1
        }
    }

    # 远端自包含 Python（仅用标准库）：单次 ssh + 单进程内存合并全部平台后一次原子替换 manifest
    $remoteDirNorm = $RemoteDir.TrimEnd([char[]]@('/'))
    $manifestPath = "${remoteDirNorm}/manifest.json"
    $payloadObj = @{
        version         = $Version
        manifest_path   = $manifestPath
        summary_base64  = $summaryBase64
        entries         = @($entries | ForEach-Object {
            @{ platform = $_.platform; name = $_.name; sha256 = $_.sha256; size = [long]$_.size }
        })
    }
    $payloadB64 = [Convert]::ToBase64String(
        [Text.Encoding]::UTF8.GetBytes(($payloadObj | ConvertTo-Json -Depth 5 -Compress))
    )
$pyScript = @'
import base64, copy, datetime, json, os, re, sys, tempfile
payload = json.loads(base64.b64decode(sys.argv[1]).decode("utf-8"))
version = str(payload["version"]).strip().lstrip("vV")
if not re.fullmatch(r"\d+\.\d+\.\d+", version):
    raise SystemExit("invalid version")
sp = json.loads(base64.b64decode(payload["summary_base64"]).decode("utf-8"))
if str(sp.get("version") or "") != version:
    raise SystemExit("summary version mismatch")
items = [str(x).strip() for x in (sp.get("release_items") or []) if str(x).strip()]
if not 3 <= len(items) <= 8:
    raise SystemExit("summary item count must be 3..8")
mpath = payload["manifest_path"]
current = {}
if os.path.isfile(mpath):
    with open(mpath, encoding="utf-8") as fh:
        current = json.load(fh)
merged = copy.deepcopy(current)
merged["latest"] = version
merged["released"] = datetime.date.today().isoformat()
merged.setdefault("files", {})
for item in payload["entries"]:
    name = item["name"]
    m = re.fullmatch(r"CareerScout-v(\d+\.\d+\.\d+)\.(?:exe|dmg)", name)
    if not m or m.group(1) != version:
        raise SystemExit("asset name version mismatch: " + name)
    merged["files"][item["platform"]] = {"name": name, "sha256": str(item["sha256"]), "size": int(item["size"])}
merged["release_notes_version"] = version
merged["release_items"] = items
merged["release_notes"] = "\n".join(chr(0x2022) + " " + x for x in items)
parent = os.path.dirname(os.path.abspath(mpath))
if not os.path.isdir(parent):
    raise SystemExit("remote manifest dir not found: " + parent)
fd, tmp = tempfile.mkstemp(prefix=".manifest.", suffix=".tmp", dir=parent)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        json.dump(merged, out, ensure_ascii=False, indent=2)
        out.write("\n")
    os.chmod(tmp, 0o644)
    os.replace(tmp, mpath)
except Exception:
    try:
        os.unlink(tmp)
    except OSError:
        pass
    raise
with open(mpath, encoding="utf-8") as fh:
    saved = json.load(fh)
assert saved.get("latest") == version, saved.get("latest")
for item in payload["entries"]:
    assert saved["files"][item["platform"]]["name"] == item["name"], saved["files"].get(item["platform"])
print("atomic manifest ok", saved["latest"], [i["platform"] for i in payload["entries"]])
'@
    $mergeOut = $pyScript | & ssh @sshOpts @keyArgs "${User}@${Host_}" "python3 - '$payloadB64'"
    if ($LASTEXITCODE -ne 0) {
        Write-Error "manifest 原子合并失败（未产生半更新 latest）：$mergeOut"
        exit 1
    }
    Write-Host "远端原子 manifest 已更新：$($mergeOut | Out-String)"
    Write-Host "镜像已更新：http://${Host_}/manifest.json（$($entries.platform -join '、')）"
}
finally {
    foreach ($f in $tempFiles) {
        if (Test-Path -LiteralPath $f) {
            Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue
        }
    }
}
