function Get-CertiPython {
    $launcher = Join-Path $root '.runtime/python-launcher.json'
    if (Test-Path -LiteralPath $launcher) {
        $config = Get-Content -LiteralPath $launcher -Raw | ConvertFrom-Json
        if (!(Test-Path -LiteralPath $config.executable)) { throw 'Configured Python is missing. Run setup.bat.' }
        if ($config.libraries) {
            $env:PYTHONPATH = $config.libraries + $(if ($env:PYTHONPATH) { [IO.Path]::PathSeparator + $env:PYTHONPATH })
        }
        return $config.executable
    }
    return (Join-Path $root '.venv/Scripts/python.exe')
}
