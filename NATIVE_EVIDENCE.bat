@echo off
setlocal
cd /d "%~dp0"
if not exist "dist\RarityMAX.exe" (
  echo Run BUILD.bat first.
  pause
  exit /b 1
)
if "%~1"=="" (
  echo Drag clean data.unity3d and one or more clean card artwork bundles onto this BAT.
  echo The report contains object metadata only; no game file is modified.
  pause
  exit /b 1
)
"dist\RarityMAX.exe" native-evidence %* --output "%CD%\native-evidence.json"
if errorlevel 1 (pause & exit /b 1)
echo Report saved: "%CD%\native-evidence.json"
pause
