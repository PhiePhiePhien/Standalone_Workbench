#!/usr/bin/env bash
set -euo pipefail
umask 077
root=$(cd "$(dirname "$0")/.." && pwd -P)
setting() {
    awk -v key="$2:" '$1 == key {
        sub(/^[^:]*:[[:space:]]*/, ""); sub(/[[:space:]]+$/, "")
        gsub(/^["\047]|["\047]$/, ""); print; exit
    }' "$1"
}
overlay="$root/proxy.yaml"
http="${http_proxy:-${HTTP_PROXY:-}}"
https="${https_proxy:-${HTTPS_PROXY:-}}"
bypass="${NO_PROXY:-},${no_proxy:-}"
if [[ -f "$overlay" ]]; then
    value=$(setting "$overlay" HTTP_PROXY)
    http=${value:-$http}
    value=$(setting "$overlay" HTTPS_PROXY)
    https=${value:-$https}
    bypass="$bypass,$(setting "$overlay" NO_PROXY)"
fi
bypass=$(printf '%s\n' "$bypass,localhost,127.0.0.1,::1" |
    awk -F, '{for (i=1;i<=NF;i++) {
        gsub(/^[[:space:]]+|[[:space:]]+$/, "", $i)
        if ($i != "" && !seen[$i]++) {printf "%s%s", sep, $i; sep=","}
    }}')
export http_proxy="$http" HTTP_PROXY="$http" https_proxy="$https" HTTPS_PROXY="$https"
export no_proxy="$bypass" NO_PROXY="$bypass"

case $(uname -s) in
    Darwin) os=macos ;;
    Linux) os=linux ;;
    *) echo "Use bin/pipe.cmd on Windows" >&2; exit 1 ;;
esac
case $(uname -m) in
    arm64|aarch64) arch=arm64 ;;
    x86_64) arch=x64 ;;
    *) echo 'Unsupported architecture' >&2; exit 1 ;;
esac

manifest="$root/runtime.yaml"
package=python
key="$os-$arch"
folder=py
exe=bin/python3
if [[ ${1:-} == tool ]]; then
    shift
    tool=${1:-list}
    if [[ $tool == list || $tool == --help ]]; then
        awk '/^tool-[a-z0-9-]+:/ {print substr($1,6,length($1)-6)}' "$manifest" | sort
        exit 0
    fi
    shift
    package=$(setting "$manifest" "tool-$tool")
    [[ $tool =~ ^[a-z][a-z0-9-]*$ && -n $package ]] || { echo "Unknown tool. Use tool list" >&2; exit 2; }
    case "$package" in
        node|git|pkg-config) exe=bin/$package ;;
        cmake)
            exe=bin/cmake
            if [[ $os == macos ]]; then exe=CMake.app/Contents/bin/cmake; fi ;;
        ninja)
            exe=ninja
            if [[ $os == linux ]]; then exe=bin/ninja; fi ;;
        uv|rg|ffmpeg) exe=$package ;;
        *) echo 'Invalid tool distribution' >&2; exit 2 ;;
    esac
    key="$package-$key"
    folder="tools/$package"
fi
url=$(setting "$manifest" "$key-url")
hash=$(setting "$manifest" "$key-sha256")
[[ $url == https://* && $hash =~ ^[0-9a-f]{64}$ ]] || { echo "Invalid runtime.yaml: $key" >&2; exit 1; }
dest="$root/runtime/$folder-${hash:0:16}"

install_distribution() (
    set -e
    mkdir -p "$(dirname "$dest")"
    stage=$(mktemp -d "$root/runtime/.setup-XXXXXXXX")
    trap 'rm -rf -- "$stage"' EXIT
    curl --proto '=https' --proto-redir '=https' -fsSL "$url" -o "$stage/download"
    if command -v sha256sum >/dev/null; then
        actual=$(sha256sum < "$stage/download")
    else
        actual=$(shasum -a 256 < "$stage/download")
    fi
    [[ ${actual%% *} == "$hash" ]] || { echo "SHA-256 mismatch" >&2; exit 1; }
    mkdir "$stage/unpacked"
    case "$package" in
        ffmpeg)
            mv "$stage/download" "$stage/unpacked/ffmpeg"
            chmod +x "$stage/unpacked/ffmpeg" ;;
        *) tar -xf "$stage/download" -C "$stage/unpacked" ;;
    esac
    source_dir="$stage/unpacked"
    if [[ ! -x "$source_dir/$exe" ]]; then
        for dir in "$stage/unpacked"/*; do
            if [[ -x "$dir/$exe" ]]; then source_dir=$dir; break; fi
        done
    fi
    [[ -x "$source_dir/$exe" ]] || { echo "Missing $exe" >&2; exit 1; }
    if [[ $package == python ]]; then
        "$source_dir/$exe" -I -c 'import sqlite3, ssl, http.server'
    elif [[ $package == ffmpeg ]]; then
        "$source_dir/$exe" -version >/dev/null
    elif [[ $package == typescript ]]; then
        "$node" "$source_dir/$exe" --version >/dev/null
    else
        "$source_dir/$exe" --version >/dev/null
    fi
    if mkdir "$dest.lock" 2>/dev/null; then
        trap 'rmdir "$dest.lock"; rm -rf -- "$stage"' EXIT
        if [[ ! -e "$dest" ]]; then mv "$source_dir" "$dest"; fi
    else
        for ((i=0; i<50; i++)); do
            if [[ -x "$dest/$exe" ]]; then break; fi
            sleep .1
        done
    fi
    [[ -x "$dest/$exe" ]] || { echo "Installation incomplete: $dest" >&2; exit 1; }
)

if [[ ! -x "$dest/$exe" ]]; then install_distribution; fi
if [[ $package == python ]]; then
    exec "$dest/$exe" -I -X utf8 "$root/app/pipe.py" "$@"
fi

export PATH="$(dirname "$dest/$exe"):$PATH"
export NPM_CONFIG_CACHE="$root/runtime/cache/npm" NPM_CONFIG_PREFIX="$root/runtime/npm"
export NPM_CONFIG_USERCONFIG="$root/runtime/npm/npmrc"
export UV_CACHE_DIR="$root/runtime/cache/uv" UV_TOOL_DIR="$root/runtime/uv/tools"
export UV_TOOL_BIN_DIR="$root/runtime/uv/bin" UV_PYTHON_INSTALL_DIR="$root/runtime/uv/python"
if [[ $tool == tsc ]]; then
    node="$dest/bin/node"
    package=typescript
    exe=bin/tsc
    url=$(setting "$manifest" typescript-url)
    hash=$(setting "$manifest" typescript-sha256)
    [[ $url == https://* && $hash =~ ^[0-9a-f]{64}$ ]] || { echo 'Invalid TypeScript distribution' >&2; exit 1; }
    dest="$root/runtime/tools/typescript-${hash:0:16}"
    if [[ ! -x "$dest/$exe" ]]; then install_distribution; fi
    exec "$node" "$dest/$exe" "$@"
fi
if [[ $package == git ]]; then
    export GIT_EXEC_PATH="$dest/libexec/git-core" GIT_TEMPLATE_DIR="$dest/share/git-core/templates"
    if [[ $os == linux ]]; then
        export PREFIX="$dest" GIT_SSL_CAINFO="${GIT_SSL_CAINFO:-$dest/ssl/cacert.pem}"
    fi
fi
exec "$(dirname "$dest/$exe")/$tool" "$@"
