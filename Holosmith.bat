@echo off
rem Holosmith one-click launcher (Windows)
title Holosmith
cd /d "%~dp0"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo Python 3.10+ is required. Install it from https://www.python.org/downloads/ and re-run.
  pause
  exit /b 1
)
%PY% launcher.py %*
if errorlevel 1 pause
