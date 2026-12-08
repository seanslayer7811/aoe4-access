@echo off
title AoE4 radial reader
rem Uses the mod's own Python environment when setup made one, else Python from PATH.
set "PY=python"
if exist "%~dp0.venv\Scripts\python.exe" set "PY=%~dp0.venv\Scripts\python.exe"
"%PY%" "%~dp0helper\radial_reader.py" %*
pause
