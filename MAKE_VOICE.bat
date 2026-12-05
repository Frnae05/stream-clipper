@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
rem Write the (English) text into voice\text.txt, save it and run this.
rem Result: voice\new_voice.wav (your voice). For Top 5 rename it to intro.wav, for the long video to long_intro.wav.
if not exist voice\text.txt (echo Create voice\text.txt with the text first & pause & exit /b)
tts_env\Scripts\python voice.py --file voice\text.txt voice\new_voice.wav
echo Done: voice\new_voice.wav
pause
