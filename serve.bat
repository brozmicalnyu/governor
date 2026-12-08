@echo off
rem Double-click to watch THE GOVERNOR locally (opens http://localhost:8000)
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0serve.ps1"
