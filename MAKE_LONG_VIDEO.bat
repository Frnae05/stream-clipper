@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set CLIPPER_PROFILE=gta6
rem Long 16:9 YouTube video (~10 min) from the 12 best moments of the last 12 hours.
rem Your voice for the intro: voice\long_intro.m4a (or .mp3/.wav) - 5-15 s recommended.
set VOICE=
for %%f in ("%~dp0voice\long_intro.*") do set VOICE=--voice "%%f"
python longform.py --hours 12 --count 12 %VOICE%
echo.
echo Done - video, thumbnail and description.txt are in the longform folder
pause
