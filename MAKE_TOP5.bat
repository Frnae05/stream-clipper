@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set CLIPPER_PROFILE=gta6
rem Joins the 5 best clips of ALL streamers into one Short (~1 min).
rem Your voice: record 5-10 s on your phone and save it as voice\intro.m4a (or .mp3/.wav)

set VOICE=
for %%f in ("%~dp0voice\intro.*") do set VOICE=--voice "%%f"
if "%VOICE%"=="" echo (No voice\intro.* - compilation without your intro. Recording one is recommended.)

for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HHmm"') do set STAMP=%%d
set FOLDERS=
for /d %%d in ("%~dp0recordings\*") do if exist "%%d\clips" call set FOLDERS=%%FOLDERS%% "%%d\clips"

python compile.py %FOLDERS% --top 5 %VOICE% --out "%~dp0top5\TOP5_%STAMP%.mp4"
echo.
echo Done - the video is in the top5 folder
pause
