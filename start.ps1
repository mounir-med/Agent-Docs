# Script de lancement du projet AI Documentation Agent

Write-Host "🚀 Lancement du projet AI Documentation Agent..." -ForegroundColor Cyan

# Vérifier que l'environnement virtuel existe
if (-not (Test-Path ".venv")) {
    Write-Host "❌ Erreur: L'environnement virtuel .venv n'existe pas!" -ForegroundColor Red
    Write-Host "Veuillez d'abord installer le projet." -ForegroundColor Yellow
    exit 1
}

# Lancer le backend en arrière-plan
Write-Host "⚙️  Lancement du backend (FastAPI)..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PWD'; Write-Host '🔧 Backend FastAPI' -ForegroundColor Green; .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000"

# Attendre 2 secondes
Start-Sleep -Seconds 2

# Lancer le frontend en arrière-plan
Write-Host "⚙️  Lancement du frontend (Vite)..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PWD\frontend'; Write-Host '🎨 Frontend Vite/React' -ForegroundColor Green; npm run dev"

# Attendre 2 secondes
Start-Sleep -Seconds 2

Write-Host ""
Write-Host "✅ Projet lancé avec succès !" -ForegroundColor Green
Write-Host ""
Write-Host "📍 URLs d'accès :" -ForegroundColor Cyan
Write-Host "  🌐 Application Frontend : http://localhost:5173/" -ForegroundColor White
Write-Host "  🔧 API Backend         : http://localhost:8000" -ForegroundColor White
Write-Host "  📚 Documentation API   : http://localhost:8000/docs" -ForegroundColor White
Write-Host ""
Write-Host "⚠️  Pour arrêter le projet, exécutez : .\stop.ps1" -ForegroundColor Yellow
Write-Host "   Ou fermez les fenêtres PowerShell qui se sont ouvertes." -ForegroundColor Yellow
