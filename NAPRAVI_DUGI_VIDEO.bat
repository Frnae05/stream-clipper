@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set CLIPPER_PROFILE=gta6
rem Dugi 16:9 YouTube video (~10 min) od 12 najboljih trenutaka iz zadnjih 12 sati.
rem Tvoj glas za uvod: glas\dugi_intro.m4a (ili .mp3/.wav) - preporuka 5-15 s.
set VOICE=
for %%f in ("%~dp0glas\dugi_intro.*") do set VOICE=--voice "%%f"
python longform.py --hours 12 --count 12 %VOICE%
echo.
echo Gotovo - video, thumbnail i opis.txt su u mapi longform
pause
