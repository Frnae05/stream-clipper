@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
rem Write the (English) text into glas\tekst.txt, save it and run this.
rem Result: glas\novi_glas.wav (your voice). For Top 5 rename it to intro.wav, for the long video to dugi_intro.wav.
if not exist glas\tekst.txt (echo Create glas\tekst.txt with the text first & pause & exit /b)
tts_env\Scripts\python glas.py --file glas\tekst.txt glas\novi_glas.wav
echo Done: glas\novi_glas.wav
pause
