$ErrorActionPreference = 'Stop'
$piterPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $piterPython)) { throw 'Crie o ambiente Python conforme o README.md.' }
& $piterPython -c "import fastapi, uvicorn, argon2, psutil, numpy, PIL"
if ($LASTEXITCODE -ne 0) { throw 'Instale requirements.txt no ambiente .venv.' }
try { $piterHealth = Invoke-RestMethod -Uri 'http://127.0.0.1:8769/api/health' -TimeoutSec 2 } catch { $piterHealth = $null }
if ($piterHealth -and ($piterHealth.application -ne 'GPiter3D' -or $piterHealth.version -ne '2.0-beta')) { throw 'A porta 8769 esta ocupada por outro servico.' }
if (-not $piterHealth) {
    $piterScript = Join-Path $PSScriptRoot 'server.py'
    $piterProcess = Start-Process -FilePath $piterPython -ArgumentList @('"'+$piterScript+'"') -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $PSScriptRoot 'beta-server.log') -RedirectStandardError (Join-Path $PSScriptRoot 'beta-error.log')
    Set-Content -LiteralPath (Join-Path $PSScriptRoot 'servidor.pid') -Value $piterProcess.Id
    for ($piterAttempt = 0; $piterAttempt -lt 20; $piterAttempt++) {
        try { $piterHealth = Invoke-RestMethod -Uri 'http://127.0.0.1:8769/api/health' -TimeoutSec 1; break } catch { Start-Sleep -Milliseconds 250 }
    }
    if (-not $piterHealth) { throw 'Servidor nao iniciou. Consulte beta-error.log.' }
}
Start-Process 'http://127.0.0.1:8769'
