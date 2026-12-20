# Install the prebuilt wasmfyi CLI for the current user.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'

    $platform = [Environment]::OSVersion.Platform
    $architecture = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
    if ($platform -eq 'Win32NT') {
        $os = 'windows'
        $binary = 'wasmfyi.exe'
    } elseif ([System.Runtime.InteropServices.RuntimeInformation]::IsOSPlatform([System.Runtime.InteropServices.OSPlatform]::OSX)) {
        $os = 'darwin'
        $binary = 'wasmfyi'
    } elseif ([System.Runtime.InteropServices.RuntimeInformation]::IsOSPlatform([System.Runtime.InteropServices.OSPlatform]::Linux)) {
        $os = 'linux'
        $binary = 'wasmfyi'
    } else {
        throw 'Supported systems: Windows, macOS, and Linux'
    }

    switch ($architecture.ToString()) {
        'X64' { $arch = 'amd64' }
        'Arm64' { $arch = 'arm64' }
        default { throw 'Supported architectures: amd64 and arm64' }
    }

    $base = if ($env:WASMFYI_DOWNLOAD_BASE) { $env:WASMFYI_DOWNLOAD_BASE.TrimEnd('/') } else { 'https://wasm.fyi/cli' }
    if (([uri]$base).Scheme -ne 'https') { throw 'WASMFYI_DOWNLOAD_BASE must use HTTPS' }
    $installRoot = if ($env:WASMFYI_INSTALL_DIR) { $env:WASMFYI_INSTALL_DIR } else { Join-Path $HOME '.wasmfyi' }
    $bin = (New-Item -ItemType Directory -Path (Join-Path $installRoot 'bin') -Force).FullName
    $tar = (Get-Command tar -CommandType Application -TotalCount 1).Source
    $work = Join-Path ([IO.Path]::GetTempPath()) ('wasmfyi-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $work | Out-Null

    try {
        $latest = Join-Path $work 'latest.txt'
        Invoke-WebRequest -UseBasicParsing -Uri "$base/latest.txt" -OutFile $latest
        $rev = (Get-Content -LiteralPath $latest -Raw).Trim()
        if ($rev -cnotmatch '^[0-9a-f]{40}$') { throw 'Invalid release revision' }

        $package = "wasmfyi-$os-$arch.tar.gz"
        $checksums = Join-Path $work 'SHA256SUMS'
        $archive = Join-Path $work $package
        Invoke-WebRequest -UseBasicParsing -Uri "$base/$rev/SHA256SUMS" -OutFile $checksums
        $checksumPattern = '^([0-9a-fA-F]{64})\s+\*?' + [regex]::Escape($package) + '$'
        $entries = @(Select-String -LiteralPath $checksums -Pattern $checksumPattern)
        if ($entries.Count -ne 1) { throw "Expected one checksum for $package" }
        $expected = $entries[0].Matches[0].Groups[1].Value

        Invoke-WebRequest -UseBasicParsing -Uri "$base/$rev/$package" -OutFile $archive
        if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $expected) {
            throw "Checksum mismatch for $package"
        }
        & $tar -xzf $archive -C $work "bin/$binary"
        if ($LASTEXITCODE -ne 0) { throw "Could not extract $package" }
        $installed = Join-Path $bin $binary
        Move-Item -LiteralPath (Join-Path (Join-Path $work 'bin') $binary) -Destination $installed -Force
    } finally {
        Remove-Item -LiteralPath $work -Recurse -Force
    }

    & $installed version
    if ($LASTEXITCODE -ne 0) { throw 'Installed executable failed to start' }

    $separator = [IO.Path]::PathSeparator
    if ($os -eq 'windows') {
        $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
        if (($userPath -split ';') -notcontains $bin) {
            [Environment]::SetEnvironmentVariable('Path', ((@($userPath, $bin) | Where-Object { $_ }) -join ';'), 'User')
        }
    }
    if ($env:PATH -split [regex]::Escape([string]$separator) -notcontains $bin) {
        $env:PATH = (@($bin, $env:PATH) | Where-Object { $_ }) -join $separator
    }

    Write-Host 'Installed wasmfyi. Run wasmfyi --help to get started.'
}
