@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
rem Spaja 5 najboljih clipova SVIH streamera u jedan Short (~1 min).
rem Tvoj glas: snimi 5-10 s na mobitel i spremi kao glas\intro.m4a (ili .mp3/.wav)

set VOICE=
for %%f in ("%~dp0glas\intro.*") do set VOICE=--voice "%%f"
if "%VOICE%"=="" echo (Nema glas\intro.* - compilation bez tvog uvoda. Preporuka: snimi uvod.)

for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HHmm"') do set STAMP=%%d
set FOLDERS=
for /d %%d in ("%~dp0snimke\*") do if exist "%%d\clips" call set FOLDERS=%%FOLDERS%% "%%d\clips"

python compile.py %FOLDERS% --top 5 %VOICE% --title "TOP {n} GTA 6 MOMENTS TODAY" --out "%~dp0top5\TOP5_%STAMP%.mp4"
echo.
echo Gotovo - video je u mapi top5
pause
