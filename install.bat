@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>&1
if errorlevel 1 goto usepython
py -3 -m venv .venv
if not errorlevel 1 goto deps
:usepython
python -m venv .venv
if errorlevel 1 goto fail
:deps
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -c "from renderer import ffmpeg, thai_font; assert thai_font(32, 600).width('ABC') > 0; print(ffmpeg())"
if errorlevel 1 goto fail
if not exist .env copy /y ".env.example" ".env" >nul
if not exist .env goto fail
echo Installation finished. Run start.bat. See README.md for .env and optional Thai voice.
exit /b 0
:fail
echo Installation failed. Install Python 3.11-3.14 and try again.
pause
exit /b 1
