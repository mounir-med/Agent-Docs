# Script d'arrêt du projet AI Documentation Agent

Write-Host "🛑 Arrêt du projet AI Documentation Agent..." -ForegroundColor Cyan

# Arrêter le backend (processus Python avec uvicorn)
Write-Host "⚙️  Arrêt du backend..." -ForegroundColor Yellow
$pythonProcesses = Get-Process -Name "python" -ErrorAction SilentlyContinue
$backendStopped = $false

foreach ($process in $pythonProcesses) {
    try {
        $commandLine = (Get-WmiObject Win32_Process -Filter "ProcessId = $($process.Id)").CommandLine
        if ($commandLine -like "*uvicorn*" -or $commandLine -like "*app.main*") {
            Stop-Process -Id $process.Id -Force -ErrorAction Stop
            $backendStopped = $true
        }
    } catch {
        # Continuer silencieusement
    }
}

if ($backendStopped) {
    Write-Host "  ✓ Backend arrêté" -ForegroundColor Green
} else {
    Write-Host "  ℹ Aucun processus backend trouvé" -ForegroundColor Gray
}

# Arrêter le frontend (processus Node avec vite)
Write-Host "⚙️  Arrêt du frontend..." -ForegroundColor Yellow
$nodeProcesses = Get-Process -Name "node" -ErrorAction SilentlyContinue
$frontendStopped = $false

foreach ($process in $nodeProcesses) {
    try {
        $commandLine = (Get-WmiObject Win32_Process -Filter "ProcessId = $($process.Id)").CommandLine
        if ($commandLine -like "*vite*" -or $commandLine -like "*npm*dev*") {
            Stop-Process -Id $process.Id -Force -ErrorAction Stop
            $frontendStopped = $true
        }
    } catch {
        # Continuer silencieusement
    }
}

if ($frontendStopped) {
    Write-Host "  ✓ Frontend arrêté" -ForegroundColor Green
} else {
    Write-Host "  ℹ Aucun processus frontend trouvé" -ForegroundColor Gray
}

Write-Host ""
Write-Host "✅ Projet arrêté avec succès !" -ForegroundColor Green
Write-Host ""
Write-Host "💡 Pour relancer le projet, exécutez : .\start.ps1" -ForegroundColor Cyan
