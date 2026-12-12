#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = Split-Path -Parent $PSScriptRoot

function Read-FlatSettings([string]$Path) {
    $config = @{}
    foreach ($line in Get-Content -LiteralPath $Path -Encoding UTF8) {
        if ($line -match '^\s*(#.*)?$') { continue }
        if ($line -notmatch '^([A-Za-z0-9_-]+):\s*(.*?)\s*$') { throw "Invalid setting in $Path" }
        $config[$Matches[1]] = $Matches[2].Trim('"').Trim("'")
    }
    return $config
}

function Install-Standalone([string]$Destination, [string]$Url, [string]$Hash) {
    if ($Url -notmatch '^https://' -or $Hash -notmatch '^[0-9a-f]{64}$') { throw 'Invalid runtime.yaml' }
    $stage = Join-Path $root ("runtime/.setup-" + [guid]::NewGuid())
    New-Item -Path $stage -ItemType Directory -Force | Out-Null
    try {
        $archive = Join-Path $stage 'python.tar.gz'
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
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash -ne $Hash) { throw 'SHA-256 mismatch' }
        & tar.exe -xzf $archive -C $stage
        if ($LASTEXITCODE) { throw 'Extraction failed' }
        & "$stage/python/python.exe" -I -c 'import sqlite3, http.server, ssl'
        if ($LASTEXITCODE) { throw 'Runtime check failed' }
        try { [IO.Directory]::Move("$stage/python", $Destination) }
        catch { if (!(Test-Path -LiteralPath "$Destination/python.exe")) { throw } }
    } finally {
        $resolved = (Resolve-Path -LiteralPath $stage).Path
        if ((Split-Path $resolved -Parent) -eq (Join-Path $root 'runtime') -and
            (Split-Path $resolved -Leaf) -match '^\.setup-[a-f0-9-]{36}$') {
            Remove-Item -LiteralPath $resolved -Force -Recurse
        }
    }
}

$previous = @{}
foreach ($key in 'HTTP_PROXY','HTTPS_PROXY','NO_PROXY') {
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
    $hash = $settings["windows-$arch-sha256"]
    if ($hash -notmatch '^[0-9a-f]{64}$') { throw 'Invalid runtime digest' }
    $dest = Join-Path $root ("runtime/py-" + $hash.Substring(0,16))
    if (!(Test-Path -LiteralPath "$dest/python.exe")) {
        Install-Standalone $dest $settings["windows-$arch-url"] $hash
    }
    & "$dest/python.exe" -I -X utf8 "$root/app/pipe.py" @args
    $result = $LASTEXITCODE
} finally {
    foreach ($key in $previous.Keys) { [Environment]::SetEnvironmentVariable($key,$previous[$key],'Process') }
}
exit $result
