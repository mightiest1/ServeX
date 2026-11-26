@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Creating Python environment...
  py -3 -m venv .venv || goto :error
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt || goto :error
if not exist .env copy .env.example .env >nul
echo.
echo ServeX is starting. Open http://127.0.0.1:8000 in your browser.
echo Dashboard: http://127.0.0.1:8000/dashboard
echo Demo key: dev-servex-key-change-me
echo Stop the server with Ctrl+C.
uvicorn app.main:app --host 127.0.0.1 --port 8000
exit /b 0
:error
echo.
echo Setup did not finish. Check that Python 3.10+ is installed and try again.
pause
exit /b 1
