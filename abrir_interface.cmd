@echo off
setlocal
cd /d "%~dp0"
rem MARKETDATA_PYTHON permite escolher outro ambiente sem alterar este arquivo.
if not defined MARKETDATA_PYTHON if exist "%~dp0.venv\Scripts\python.exe" set "MARKETDATA_PYTHON=%~dp0.venv\Scripts\python.exe"
if not defined MARKETDATA_PYTHON set "MARKETDATA_PYTHON=%USERPROFILE%\anaconda3\envs\P314\python.exe"
if not exist "%MARKETDATA_PYTHON%" (
    echo Interpretador nao encontrado: "%MARKETDATA_PYTHON%"
    echo Defina MARKETDATA_PYTHON com o caminho do Python que possui as dependencias do projeto.
    pause
    exit /b 1
)
"%MARKETDATA_PYTHON%" -B -c "import streamlit, duckdb, polars, pyarrow.parquet"
if errorlevel 1 (
    echo O ambiente escolhido nao possui as dependencias necessarias ou uma delas esta quebrada.
    echo Se o erro acima cita pyarrow, consulte docs\operacao\DEPENDENCIAS_P314.md, secao Reparo do pyarrow.
    echo Consulte tambem a secao de execucao no README.md.
    pause
    exit /b 1
)
echo Iniciando a interface em http://127.0.0.1:8501
echo Mantenha esta janela aberta enquanto usa o programa.
"%MARKETDATA_PYTHON%" -B -m streamlit run "%~dp0ui\app.py" --server.address=127.0.0.1 --server.port=8501 --server.headless=false --browser.gatherUsageStats=false
if errorlevel 1 (
    echo A interface encerrou com erro. Consulte a mensagem acima.
    pause
    exit /b 1
)
