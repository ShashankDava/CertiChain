param([Parameter(Mandatory=$true)][ValidateSet('Start','Stop')][string]$Action)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$runtime = Join-Path $root '.runtime'
$manifest = Join-Path $runtime 'services.json'
$chainStop = Join-Path $runtime 'chain.stop'
. (Join-Path $PSScriptRoot "python-runtime.ps1")
$python = Get-CertiPython

function Stop-CertiChain {
    if (!(Test-Path -LiteralPath $manifest)) { return }
    $services = ConvertFrom-Json -InputObject (Get-Content -LiteralPath $manifest -Raw)
    for ($index = $services.Count - 1; $index -ge 0; $index--) {
        $service = $services[$index]
        $process = Get-Process -Id $service.id -ErrorAction SilentlyContinue
        if ($process -and $process.StartTime.ToUniversalTime().Ticks.ToString() -eq $service.started) {
            if ($service.name -eq 'chain') {
                New-Item -Path $chainStop -ItemType File -Force | Out-Null
                if (!$process.WaitForExit(20000)) {
                    throw 'Ethereum is still closing. Wait briefly and run stop.bat again.'
                }
            } else {
                if ($service.name -eq 'backend') {
                    $workers = Get-CimInstance Win32_Process -Filter "ParentProcessId = $($process.Id)" |
                        Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*-m flask --app backend/app.py run*' }
                    foreach ($worker in $workers) {
                        Stop-Process -Id $worker.ProcessId -ErrorAction SilentlyContinue
                    }
                }
                if (!$process.HasExited) {
                    Stop-Process -InputObject $process
                    $process.WaitForExit(5000) | Out-Null
                }
            }
        }
    }
    Remove-Item -LiteralPath $manifest
    if (Test-Path -LiteralPath $chainStop) { Remove-Item -LiteralPath $chainStop }
}

if ($Action -eq 'Stop') {
    Stop-CertiChain
    Write-Host 'CertiChain services stopped.'
    exit
}
if (!(Test-Path -LiteralPath $python) -or !(Test-Path -LiteralPath '.env') -or !(Test-Path -LiteralPath 'node_modules')) {
    throw 'Run setup.bat first.'
}
if (Test-Path -LiteralPath $manifest) { throw 'Run stop.bat before restarting CertiChain.' }
$ports = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() |
    Where-Object { $_.Address.Equals([Net.IPAddress]::Loopback) -or $_.Address.Equals([Net.IPAddress]::Any) -or $_.Address.Equals([Net.IPAddress]::IPv6Any) } |
    ForEach-Object { $_.Port }
foreach ($port in 8545,5000,5173) {
    if ($ports -contains $port) { throw "Port $port is already in use." }
}
$null = New-Item -Path $runtime -ItemType Directory -Force
$script:services = @()
$node = (Get-Command node -CommandType Application | Select-Object -First 1).Source
$env:HARDHAT_DISABLE_TELEMETRY_PROMPT = 'true'

function Start-CertiService($name, $exe, $arguments, $working) {
    $process = Start-Process -FilePath $exe -ArgumentList $arguments -WorkingDirectory $working -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runtime "$name.log") -RedirectStandardError (Join-Path $runtime "$name.error.log")
    $script:services += @{name=$name;id=$process.Id;started=$process.StartTime.ToUniversalTime().Ticks.ToString()}
    ConvertTo-Json -InputObject @($script:services) | Set-Content -LiteralPath $manifest
}
function Wait-CertiService($name, $address, $rpc=$false) {
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        try {
            if ($rpc) {
                $response = Invoke-RestMethod $address -Method Post -ContentType 'application/json' -Body '{"jsonrpc":"2.0","method":"eth_chainId","params":[],"id":1}' -TimeoutSec 2
                if ($response.result -eq '0x7a69') { return }
            } else {
                $null = Invoke-WebRequest $address -UseBasicParsing -TimeoutSec 2
                return
            }
        } catch { }
        Start-Sleep -Milliseconds 500
    }
    throw "$name did not become ready. Check .runtime/$name.error.log."
}

try {
    & $python scripts/check_registry.py
    if ($LASTEXITCODE -ne 0) { throw 'The stored registry configuration could not be validated.' }
    Start-CertiService 'chain' $node @('blockchain/scripts/persistent-node.cjs') $root
    Wait-CertiService 'chain' 'http://127.0.0.1:8545' $true
    & npm.cmd run deploy -w blockchain
    if ($LASTEXITCODE -ne 0) { throw 'Contract deployment failed.' }
    Start-CertiService 'backend' $python @('-m','flask','--app','backend/app.py','run','--host','127.0.0.1','--no-reload') $root
    Wait-CertiService 'backend' 'http://127.0.0.1:5000/api/stats'
    Start-CertiService 'frontend' $node @('../node_modules/vite/bin/vite.js','--host','127.0.0.1') (Join-Path $root 'frontend')
    Wait-CertiService 'frontend' 'http://127.0.0.1:5173'
    Wait-CertiService 'frontend API proxy' 'http://127.0.0.1:5173/api/stats'
    Write-Host 'CertiChain is ready at http://127.0.0.1:5173'
    Write-Host 'Ethereum records are stored in .runtime/ethereum.'
} catch {
    Stop-CertiChain
    throw
}
