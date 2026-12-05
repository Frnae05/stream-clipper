@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set CLIPPER_PROFILE=gta6
echo ============================================================
echo   GTA VI CLIPPER - records and clips streamers automatically
echo   Every streamer gets their own window. The windows wait for
echo   the stream to start, so you can launch them early.
echo   The PC must NOT be shut down while recording.
echo   Clips: %~dp0recordings\^<streamer^>\clips
echo   Stop: Ctrl+C in each window
echo   If a streamer is already running, the new window closes itself.
echo ============================================================

rem Raw recordings are kept (for long videos): ~3 GB/h per streamer.
rem --no-voice: the voice hook is added only to clips you post (add_voice.py), otherwise recorders fall behind.
start "Kai Cenat" cmd /k python live.py kaicenat --dir "%~dp0recordings\kaicenat" --record --ai --no-voice --streamer "Kai Cenat"
start "IShowSpeed" cmd /k python live.py ishowspeed --dir "%~dp0recordings\ishowspeed" --record --ai --no-voice --streamer IShowSpeed
start "Jynxzi" cmd /k python live.py jynxzi --dir "%~dp0recordings\jynxzi" --record --ai --no-voice --streamer Jynxzi
rem Lacy stopped playing GTA on 19 Nov at 3 am (IRL) - replaced by Jynxzi:
rem start "Lacy" cmd /k python live.py lacy --dir "%~dp0recordings\lacy" --record --ai --no-voice --streamer Lacy

rem --- More streamers. Tested: 5 at once + Chrome = 100 %% CPU and Chrome freezes.
rem --- At most 3-4 at once. To enable one, remove "rem " at the start of the line:
rem start "xQc" cmd /k python live.py xqc --dir "%~dp0recordings\xqc" --record --ai --delete-segments --streamer xQc
rem start "ohnePixel" cmd /k python live.py ohnepixel --dir "%~dp0recordings\ohnepixel" --record --ai --delete-segments --streamer ohnePixel
rem start "TheBurntPeanut" cmd /k python live.py theburntpeanut --dir "%~dp0recordings\theburntpeanut" --record --ai --delete-segments --streamer TheBurntPeanut
rem start "Jasontheween" cmd /k python live.py jasontheween --dir "%~dp0recordings\jasontheween" --record --ai --delete-segments --streamer Jasontheween
rem start "Stable Ronaldo" cmd /k python live.py stableronaldo --dir "%~dp0recordings\stableronaldo" --record --ai --delete-segments --streamer "Stable Ronaldo"
rem start "Ludwig" cmd /k python live.py ludwig --dir "%~dp0recordings\ludwig" --record --ai --delete-segments --streamer Ludwig
rem start "IShowSpeed YT" cmd /k python live.py ishowspeed_yt --dir "%~dp0recordings\ishowspeed_yt" --record --ai --delete-segments --streamer IShowSpeed --url https://www.youtube.com/@IShowSpeed/live

echo.
echo Started. You can close this window.
timeout /t 15
