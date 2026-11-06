@echo off
echo ========================================
echo  Arret du projet AI Documentation
echo ========================================
echo.

echo Arret du backend...
taskkill /F /FI "WINDOWTITLE eq Backend - FastAPI*" 2>nul
taskkill /F /IM python.exe /FI "IMAGENAME eq python.exe" 2>nul

echo Arret du frontend...
taskkill /F /FI "WINDOWTITLE eq Frontend - Vite*" 2>nul
taskkill /F /IM node.exe /FI "IMAGENAME eq node.exe" 2>nul

echo.
echo ========================================
echo  Projet arrete avec succes !
echo ========================================
echo.
echo Pour relancer : Executez start.bat ou start.ps1
echo.
pause
