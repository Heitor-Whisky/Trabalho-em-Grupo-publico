@echo off
setlocal
rem Abre as planilhas da entrega vigente: o painel contabil v13 e a planilha de leitura da base didatica v13.
set "PAINEL=%~dp0..\..\PAINEL_FUNDAMENTOS_MESTRADO_v13.xlsx"
set "ESTUDO=%~dp0..\..\BASE_ESTUDO_MESTRADO_v13.xlsx"
set "FALTA="
if not exist "%PAINEL%" set "FALTA=1" & echo Painel nao encontrado: PAINEL_FUNDAMENTOS_MESTRADO_v13.xlsx
if not exist "%ESTUDO%" set "FALTA=1" & echo Planilha do estudo nao encontrada: BASE_ESTUDO_MESTRADO_v13.xlsx
if defined FALTA (
  echo Consulte LEIA_ME.md.
  pause
  exit /b 1
)
start "" "%PAINEL%"
start "" "%ESTUDO%"
