#!/usr/bin/env bash
# Career Scout macOS DMG 构建脚本。
#
# 前置校验前端 dist 与打包依赖，调用 PyInstaller 按
# packaging/career_scout_macos.spec 构建 CareerScout.app，
# 再用 hdiutil 打成 .release/CareerScout-v{version}.dmg。
# 任一步失败非零退出；成功输出产物绝对路径。
#
# 在 macOS 的项目根目录执行：bash packaging/build_dmg.sh

set -euo pipefail

# 项目根（脚本在 packaging/ 下，父目录即项目根）
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

if [[ "$(uname)" != "Darwin" ]]; then
    echo "错误：本脚本只能在 macOS 上运行（PyInstaller 不支持跨平台编译）" >&2
    exit 1
fi

# ---------------------------------------------------------------------------
# 1. 从 pyproject.toml 读版本
# ---------------------------------------------------------------------------
VERSION="$(sed -n 's/^version *= *"\([^"]*\)".*/\1/p' pyproject.toml | head -n1)"
if [[ -z "$VERSION" ]]; then
    echo "错误：pyproject.toml 未找到 version 字段" >&2
    exit 1
fi
echo "Career Scout 版本：$VERSION"

# ---------------------------------------------------------------------------
# 2. 前端构建（产物不入库，发布前始终用最新源码现场构建）
# ---------------------------------------------------------------------------
echo '使用最新源码构建前端（产物不入库，发布前现场构建）...'
(
    cd webui
    if [[ ! -d 'node_modules' ]]; then
        echo '> npm ci'
        npm ci
    fi
    echo '> npm run build'
    npm run build
)
if [[ ! -f 'webui/dist/index.html' ]]; then
    echo "错误：前端构建后仍无 webui/dist/index.html" >&2
    exit 1
fi

# ---------------------------------------------------------------------------
# 3. 打包依赖校验（缺失则自动安装并复检，与 build_exe.ps1 一致）
# ---------------------------------------------------------------------------
if ! uv run --project "$PROJECT_ROOT" python -c 'import PyInstaller, webview' 2>/dev/null; then
    echo '打包依赖缺失，执行安装：pyinstaller pywebview pyobjc-framework-Cocoa pyobjc-framework-WebKit'
    uv pip install pyinstaller pywebview pyobjc-framework-Cocoa pyobjc-framework-WebKit
    uv run --project "$PROJECT_ROOT" python -c 'import PyInstaller, webview'
fi

# ---------------------------------------------------------------------------
# 3.5 临时工作目录、trap 清理与 .icns / mirror_host.txt 恢复（FR-038 与 build_exe.ps1 对齐）
# ---------------------------------------------------------------------------
BUILD_TMP="$(mktemp -d "${TMPDIR:-/tmp}/career-scout-dmg.XXXXXX")"
PYI_WORK="$BUILD_TMP/pyi"
STAGING_DIR="$BUILD_TMP/staging"
MIRROR_BAK="$BUILD_TMP/mirror_host.bak"
mkdir -p "$PYI_WORK" "$STAGING_DIR"

MIRROR_HOST_PATH='webui/mirror_host.txt'
MIRROR_EXISTED=0
MIRROR_WRITTEN=0
if [[ -f "$MIRROR_HOST_PATH" ]]; then
    cp -p "$MIRROR_HOST_PATH" "$MIRROR_BAK"
    MIRROR_EXISTED=1
fi
ICNS_PATH='packaging/assets/career_scout.icns'
ICNS_CREATED=0

cleanup_all() {
    if [[ "${MIRROR_WRITTEN:-0}" == "1" ]]; then
        if [[ "${MIRROR_EXISTED:-0}" == "1" && -f "${MIRROR_BAK:-}" ]]; then
            cp "$MIRROR_BAK" "$MIRROR_HOST_PATH"
        else
            rm -f "$MIRROR_HOST_PATH"
        fi
    fi
    if [[ "${ICNS_CREATED:-0}" == "1" ]]; then
        rm -f "$ICNS_PATH"
    fi
    if [[ -n "${BUILD_TMP:-}" ]]; then
        rm -rf "$BUILD_TMP"
    fi
    rm -rf "$PROJECT_ROOT/build" "$PROJECT_ROOT/dist"
}
# trap 在写 mirror_host.txt / 生成图标 / PyInstaller 之前安装，失败退出也会恢复
trap cleanup_all EXIT

ICNS_EXISTED=0
if [[ -d 'packaging/assets/icon.iconset' ]]; then
    if command -v iconutil >/dev/null 2>&1; then
        if [[ -f "$ICNS_PATH" ]]; then ICNS_EXISTED=1; fi
        echo '> iconutil 生成 career_scout.icns'
        iconutil -c icns 'packaging/assets/icon.iconset' -o "$ICNS_PATH"
        if [[ "$ICNS_EXISTED" == "0" ]]; then ICNS_CREATED=1; fi
    else
        echo '警告：未找到 iconutil，.app 将使用默认图标' >&2
    fi
fi

INJECT_HOST="${CAREER_SCOUT_MIRROR_HOST:-${MIRROR_HOST:-}}"
if [[ -n "$INJECT_HOST" ]]; then
    printf '%s' "$INJECT_HOST" > "$MIRROR_HOST_PATH"
    MIRROR_WRITTEN=1
    echo '已从环境变量注入更新镜像地址'
else
    echo '未设置 CAREER_SCOUT_MIRROR_HOST / MIRROR_HOST：跳过镜像地址注入'
fi

# ---------------------------------------------------------------------------
# 4. PyInstaller 构建 .app（临时目录作工作目录避免仓库 packaging/ 包遮蔽，与 build_exe.ps1 一致）
# ---------------------------------------------------------------------------
echo '> uv run --no-sync python -m PyInstaller packaging/career_scout_macos.spec --noconfirm (temp cwd)'
(
    cd "$PYI_WORK"
    uv run --project "$PROJECT_ROOT" --no-sync python -m PyInstaller \
        "$PROJECT_ROOT/packaging/career_scout_macos.spec" --noconfirm \
        --distpath "$PROJECT_ROOT/dist" --workpath "$PYI_WORK/build"
)

if [[ ! -d 'dist/CareerScout.app' ]]; then
    echo "错误：构建完成但未找到 dist/CareerScout.app" >&2
    exit 1
fi

# ---------------------------------------------------------------------------
# 5. hdiutil 打 DMG
# ---------------------------------------------------------------------------
mkdir -p .release
DMG_NAME="CareerScout-v${VERSION}.dmg"
DMG_PATH="$PROJECT_ROOT/.release/$DMG_NAME"

cp -R 'dist/CareerScout.app' "$STAGING_DIR/"
ln -s /Applications "$STAGING_DIR/Applications"

rm -f "$DMG_PATH"
hdiutil create \
    -volname "CareerScout" \
    -srcfolder "$STAGING_DIR" \
    -ov \
    -format UDZO \
    "$DMG_PATH"

echo "构建成功：$DMG_PATH"
echo "$DMG_PATH"
