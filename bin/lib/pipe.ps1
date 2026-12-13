#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

function Read-FlatSettings([string]$Path) {
    $config = @{}
    foreach ($line in Get-Content -LiteralPath $Path -Encoding UTF8) {
        if ($line -match '^\s*(#.*)?$') { continue }
        if ($line -notmatch '^([A-Za-z0-9_-]+):\s*(.*?)\s*$') { throw "Invalid setting in $Path" }
        $config[$Matches[1]] = $Matches[2].Trim('"').Trim("'")
    }
    return $config
}

function Get-StandaloneEntry([string]$Package) {
    switch ($Package) {
        'typescript' { 'bin/tsc' }
        'git' { 'cmd/git.exe' }
        'cmake' { 'bin/cmake.exe' }
        'pkg-config' { 'bin/pkg-config.exe' }
        default { "$Package.exe" }
    }
}

function Install-Standalone([string]$Destination, [string]$Url, [string]$Hash, [string]$Package, [string]$Node) {
    if ($Url -notmatch '^https://' -or $Hash -notmatch '^[0-9a-f]{64}$') { throw 'Invalid runtime.yaml' }
    $stage = Join-Path $root ("runtime/.setup-" + [guid]::NewGuid())
    New-Item -Path $stage -ItemType Directory -Force | Out-Null
    try {
        $archive = Join-Path $stage 'download'
        $unpacked = Join-Path $stage 'unpacked'
        New-Item -Path $unpacked -ItemType Directory | Out-Null
        $download = @{Uri=$Url; OutFile=$archive; UseBasicParsing=$true; ErrorAction='Stop'}
        $bypass = $false
        foreach ($entry in $env:NO_PROXY.Split(',')) {
            $suffix = $entry.Trim().TrimStart('.')
            $domain = ([uri]$Url).DnsSafeHost
            if ($suffix -eq '*' -or $domain -eq $suffix -or $domain.EndsWith(".$suffix")) { $bypass=$true }
        }
        if ($env:HTTPS_PROXY -and !$bypass) {
            $download.Proxy = $env:HTTPS_PROXY
            $download.ProxyUseDefaultCredentials = $true
        }
        if ($bypass) {
            & curl.exe --fail --silent --show-error --location --noproxy '*' --output $archive $Url
            if ($LASTEXITCODE) { throw 'Download failed' }
        } else {
            Invoke-WebRequest @download
        }
        $sha = [Security.Cryptography.SHA256]::Create()
        $file = [IO.File]::OpenRead($archive)
        try { $actual = [BitConverter]::ToString($sha.ComputeHash($file)).Replace('-', '') }
        finally { $file.Dispose(); $sha.Dispose() }
        if ($actual -ne $Hash) { throw 'SHA-256 mismatch' }
        $entry = Get-StandaloneEntry $Package
        if ($Package -eq 'ffmpeg') {
            # The verified download is the executable itself.
            [IO.File]::Move($archive, (Join-Path $unpacked $entry))
        } else {
            & tar.exe -xf $archive -C $unpacked
            if ($LASTEXITCODE) { throw 'Extraction failed' }
        }
        $source = $unpacked
        if (!(Test-Path -LiteralPath "$source/$entry" -PathType Leaf)) {
            # Archives may include one enclosing directory (e.g. cmake-<version>).
            $folders = @(Get-ChildItem -LiteralPath $unpacked -Directory |
                Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName $entry) -PathType Leaf })
            if ($folders.Count -ne 1) { throw "Expected one $entry in $Package archive" }
            $source = $folders[0].FullName
        }
        $exe = Join-Path $source $entry
        if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Missing $entry" }
        if ($Package -eq 'python') { & $exe -I -c 'import sqlite3, http.server, ssl' }
        elseif ($Package -eq 'typescript') { & $Node $exe --version | Out-Null }
        elseif ($Package -eq 'ffmpeg') { & $exe -version | Out-Null }
        else { & $exe --version | Out-Null }
        if ($LASTEXITCODE) { throw "$Package runtime check failed" }
        try { [IO.Directory]::Move($source, $Destination) }
        catch { if (!(Test-Path -LiteralPath "$Destination/$entry")) { throw } }
    } finally {
        $resolved = (Resolve-Path -LiteralPath $stage).Path
        if ((Split-Path $resolved -Parent) -eq (Join-Path $root 'runtime') -and
            (Split-Path $resolved -Leaf) -match '^\.setup-[a-f0-9-]{36}$') {
            Remove-Item -LiteralPath $resolved -Force -Recurse
        }
    }
}

$previous = @{}
$toolMode = $args.Count -gt 0 -and $args[0] -ceq 'tool'
$keys = @('HTTP_PROXY','HTTPS_PROXY','NO_PROXY')
if ($toolMode) {
    $keys += @('PATH','NPM_CONFIG_CACHE','NPM_CONFIG_PREFIX','NPM_CONFIG_USERCONFIG',
        'UV_CACHE_DIR','UV_TOOL_DIR','UV_TOOL_BIN_DIR','UV_PYTHON_INSTALL_DIR')
}
foreach ($key in $keys) {
    $previous[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
}
try {
    $overlay = @{}
    if (Test-Path -LiteralPath "$root/proxy.yaml") { $overlay = Read-FlatSettings "$root/proxy.yaml" }
    foreach ($key in 'HTTP_PROXY','HTTPS_PROXY') {
        if ($overlay[$key]) { [Environment]::SetEnvironmentVariable($key, $overlay[$key], 'Process') }
    }
    $env:NO_PROXY = (("$env:NO_PROXY," + $overlay.NO_PROXY + ',localhost,127.0.0.1,::1').Split(',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ } | Select-Object -Unique) -join ','
    $arch = switch ($env:PROCESSOR_ARCHITECTURE) {
        'AMD64' { 'x64' }
        'ARM64' { 'arm64' }
        default { throw 'Unsupported Windows architecture' }
    }
    $settings = Read-FlatSettings "$root/runtime.yaml"
    $package = 'python'
    $key = "windows-$arch"
    $folder = 'py'
    if ($toolMode) {
        if ($args.Count -lt 2 -or $args[1] -in 'list','--help') {
            $settings.Keys | Where-Object { $_ -like 'tool-*' } | Sort-Object |
                ForEach-Object { $_.Substring(5) }
            exit 0
        }
        $tool = $args[1]
        $target = $settings["tool-$tool"]
        if ($tool -cnotmatch '^[a-z][a-z0-9-]*$' -or !$target) { throw "Unknown tool. Use tool list" }
        $package = $target
        if ($package -notin 'node','uv','git','cmake','ninja','rg','pkg-config','ffmpeg') { throw 'Invalid tool distribution' }
        $key = "$package-$key"
        $folder = "tools/$package"
    }
    $hash = $settings["$key-sha256"]
    if ($hash -notmatch '^[0-9a-f]{64}$') { throw "Invalid runtime digest: $key" }
    $dest = Join-Path $root ("runtime/$folder-" + $hash.Substring(0,16))
    $program = Join-Path $dest (Get-StandaloneEntry $package)
    if (!(Test-Path -LiteralPath $program -PathType Leaf)) {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dest) | Out-Null
        Install-Standalone $dest $settings["$key-url"] $hash $package
    }
    if (!$toolMode) {
        & $program -I -X utf8 "$root/app/pipe.py" @args
    } else {
        $extra = @()
        if ($args.Count -gt 2) { $extra = $args[2..($args.Count - 1)] }
        $env:PATH = "$(Split-Path -Parent $program);$env:PATH"
        $homeDir = Join-Path $root 'runtime'
        $env:NPM_CONFIG_CACHE = "$homeDir/cache/npm"
        $env:NPM_CONFIG_PREFIX = "$homeDir/npm"
        $env:NPM_CONFIG_USERCONFIG = "$homeDir/npm/npmrc"
        $env:UV_CACHE_DIR = "$homeDir/cache/uv"
        $env:UV_TOOL_DIR = "$homeDir/uv/tools"
        $env:UV_TOOL_BIN_DIR = "$homeDir/uv/bin"
        $env:UV_PYTHON_INSTALL_DIR = "$homeDir/uv/python"
        if ($tool -eq 'tsc') {
            $digest = $settings['typescript-sha256']
            if ($digest -notmatch '^[0-9a-f]{64}$') { throw 'Invalid TypeScript digest' }
            $compiler = Join-Path $root ("runtime/tools/typescript-" + $digest.Substring(0,16))
            if (!(Test-Path -LiteralPath "$compiler/bin/tsc")) {
                Install-Standalone $compiler $settings['typescript-url'] $digest 'typescript' $program
            }
            & $program "$compiler/bin/tsc" @extra
        } elseif ($tool -in 'npm','npx') {
            & $program "$dest/node_modules/npm/bin/$tool-cli.js" @extra
        } elseif ($tool -eq 'uvx') {
            & "$dest/uvx.exe" @extra
        } else {
            & $program @extra
        }
    }
    $result = $LASTEXITCODE
} finally {
    foreach ($key in $previous.Keys) { [Environment]::SetEnvironmentVariable($key,$previous[$key],'Process') }
}
exit $result
