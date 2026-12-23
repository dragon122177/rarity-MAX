@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul || (echo Install Python 3.12 x64 from python.org and enable the launcher. & exit /b 1)
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || exit /b 1
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt || exit /b 1
"%PY%" -m unittest discover -s tests -v || exit /b 1
"%PY%" -m PyInstaller --noconfirm --clean --onefile --console --name RarityMAX --collect-all UnityPy --collect-all texture2ddecoder --collect-all astc_encoder --collect-all etcpak app.py || exit /b 1
echo.
echo Build complete: "%CD%\dist\RarityMAX.exe"
exit /b 0
