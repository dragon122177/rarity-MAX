@echo off
setlocal
cd /d "%~dp0"
if not exist "dist\RarityMAX.exe" (
  echo Run BUILD.bat first.
  exit /b 1
)
if "%~1"=="" (
  echo Drag the clean data.unity3d onto this BAT.
  exit /b 1
)
set "OUT=%~dp0native-finishes.json"
if not "%~2"=="" set "OUT=%~f2"
if exist "%OUT%" (
  echo Output already exists. Specify a new output filename or rename the existing file.
  exit /b 1
)
"dist\RarityMAX.exe" extract-native "%~f1" --output "%OUT%" || exit /b 1
echo Editable native finish library: "%OUT%"
exit /b 0
