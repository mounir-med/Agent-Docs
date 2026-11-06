@echo off
echo ========================================
echo  Lancement du projet AI Documentation
echo ========================================
echo.

REM Lancer le backend
echo [1/2] Lancement du backend...
start "Backend - FastAPI" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000"

REM Attendre 2 secondes
timeout /t 2 /nobreak >nul

REM Lancer le frontend
echo [2/2] Lancement du frontend...
start "Frontend - Vite" cmd /k "cd frontend && npm run dev"

REM Attendre 2 secondes
timeout /t 2 /nobreak >nul

echo.
echo ========================================
echo  Projet lance avec succes !
echo ========================================
echo.
echo URLs d'acces :
echo   Application : http://localhost:5173/
echo   API Backend : http://localhost:8000
echo   API Docs    : http://localhost:8000/docs
echo.
echo Pour arreter : Fermez les fenetres CMD ou executez stop.bat
echo.
pause
