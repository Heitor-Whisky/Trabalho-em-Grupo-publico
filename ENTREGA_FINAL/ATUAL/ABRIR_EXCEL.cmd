@echo off
setlocal
set "PAINEL=%~dp0..\..\PAINEL_FUNDAMENTOS_MESTRADO_v10g.xlsx"
if not exist "%PAINEL%" (
  echo Painel nao encontrado. Consulte LEIA_ME.md.
  pause
  exit /b 1
)
start "" "%PAINEL%"
