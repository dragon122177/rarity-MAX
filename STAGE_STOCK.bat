@echo off
setlocal
cd /d "%~dp0"
if not exist "dist\RarityMAX.exe" (
  echo Run BUILD.bat first.
  exit /b 1
)
if "%~2"=="" (
  echo Usage: STAGE_STOCK.bat clean-data.unity3d priority1.vcvhrare [priority2.vcvhrare ...] [--metadata global-metadata.dat]
  echo Metadata defaults to il2cpp_data\Metadata\global-metadata.dat next to the source.
  echo Output is a NEW local staging folder, not an installation.
  exit /b 1
)
if exist "%CD%\stock-stage" (
  echo stock-stage already exists. Move it aside before staging again.
  exit /b 1
)
"dist\RarityMAX.exe" stage-stock %* --output "%CD%\stock-stage" || exit /b 1
echo Review stock-stage\receipt.json. Unsupported recipes were not applied.
echo The game and source were not modified. No game rendering test has been performed.
exit /b 0
