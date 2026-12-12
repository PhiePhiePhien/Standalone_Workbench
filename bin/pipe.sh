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
    *) echo "Use bin/pipe.ps1 on Windows" >&2; exit 1 ;;
esac
case $(uname -m) in
    arm64|aarch64) arch=arm64 ;;
    x86_64) arch=x64 ;;
    *) echo 'Unsupported architecture' >&2; exit 1 ;;
esac

url=$(setting "$root/runtime.yaml" "$os-$arch-url")
hash=$(setting "$root/runtime.yaml" "$os-$arch-sha256")
[[ $url == https://* && $hash =~ ^[0-9a-f]{64}$ ]] || { echo "Invalid runtime.yaml" >&2; exit 1; }
dest="$root/runtime/py-${hash:0:16}"
if [[ ! -x "$dest/bin/python3" ]]; then
    mkdir -p "$root/runtime"
    stage=$(mktemp -d "$root/runtime/.setup-XXXXXXXX")
    trap 'rm -rf -- "$stage"' EXIT
    curl --proto '=https' --proto-redir '=https' -fsSL "$url" -o "$stage/python.tar.gz"
    if command -v sha256sum >/dev/null; then
        actual=$(sha256sum < "$stage/python.tar.gz")
    else
        actual=$(shasum -a 256 < "$stage/python.tar.gz")
    fi
    [[ ${actual%% *} == "$hash" ]] || { echo "SHA-256 mismatch" >&2; exit 1; }
    tar -xzf "$stage/python.tar.gz" -C "$stage"
    "$stage/python/bin/python3" -I -c 'import sqlite3, ssl, http.server'
    "$stage/python/bin/python3" -I -c '
import os, sys
try:
    os.rename(sys.argv[1], sys.argv[2])
except OSError:
    if not os.access(sys.argv[2]+"/bin/python3", os.X_OK):
        raise
' "$stage/python" "$dest"
    rm -rf -- "$stage"
    trap - EXIT
fi
exec "$dest/bin/python3" -I -X utf8 "$root/app/pipe.py" "$@"
