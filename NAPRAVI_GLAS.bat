@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
rem Upisi engleski tekst u glas\tekst.txt, spremi i pokreni ovo.
rem Rezultat: glas\novi_glas.wav (tvoj glas). Za Top 5 preimenuj u intro.wav, za dugi video u dugi_intro.wav.
if not exist glas\tekst.txt (echo Napravi glas\tekst.txt s tekstom & pause & exit /b)
tts_env\Scripts\python glas.py --file glas\tekst.txt glas\novi_glas.wav
echo Gotovo: glas\novi_glas.wav
pause
