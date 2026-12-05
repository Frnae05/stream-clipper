@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set CLIPPER_PROFILE=gta6
echo ============================================================
echo   GTA VI CLIPPER - snima i clipa streamere automatski
echo   Svaki streamer dobije svoj prozor. Prozori cekaju da
echo   stream krene, pa ih slobodno pokreni ranije.
echo   Racunalo NE SMIJE biti ugaseno dok snima.
echo   Clipovi: %~dp0snimke\^<streamer^>\clips
echo   Kraj: u svakom prozoru Ctrl+C
echo   Ako je streamer vec pokrenut, novi prozor se sam zatvori.
echo ============================================================

rem Sirove snimke se cuvaju (za duge videe): ~3 GB/h po streameru na disku D.
rem --no-voice: glas se dodaje samo clipovima za objavu (dodaj_glas.py), inace snimaci kasne.
start "Kai Cenat" cmd /k python live.py kaicenat --dir "%~dp0snimke\kaicenat" --record --ai --no-voice --streamer "Kai Cenat"
start "IShowSpeed" cmd /k python live.py ishowspeed --dir "%~dp0snimke\ishowspeed" --record --ai --no-voice --streamer IShowSpeed
start "Jynxzi" cmd /k python live.py jynxzi --dir "%~dp0snimke\jynxzi" --record --ai --no-voice --streamer Jynxzi
rem Lacy 19.11. u 3h vise nije igrao GTA (IRL) - zamijenjen Jynxzijem:
rem start "Lacy" cmd /k python live.py lacy --dir "%~dp0snimke\lacy" --record --ai --no-voice --streamer Lacy

rem --- Dodatni streameri. Testirano: 5 odjednom + Chrome = procesor 100 %% i Chrome se zamrzava.
rem --- Najvise 3-4 odjednom. Za ukljucivanje makni "rem " s pocetka retka:
rem start "xQc" cmd /k python live.py xqc --dir "%~dp0snimke\xqc" --record --ai --delete-segments --streamer xQc
rem start "ohnePixel" cmd /k python live.py ohnepixel --dir "%~dp0snimke\ohnepixel" --record --ai --delete-segments --streamer ohnePixel
rem start "TheBurntPeanut" cmd /k python live.py theburntpeanut --dir "%~dp0snimke\theburntpeanut" --record --ai --delete-segments --streamer TheBurntPeanut
rem start "Jasontheween" cmd /k python live.py jasontheween --dir "%~dp0snimke\jasontheween" --record --ai --delete-segments --streamer Jasontheween
rem start "Stable Ronaldo" cmd /k python live.py stableronaldo --dir "%~dp0snimke\stableronaldo" --record --ai --delete-segments --streamer "Stable Ronaldo"
rem start "Ludwig" cmd /k python live.py ludwig --dir "%~dp0snimke\ludwig" --record --ai --delete-segments --streamer Ludwig
rem start "IShowSpeed YT" cmd /k python live.py ishowspeed_yt --dir "%~dp0snimke\ishowspeed_yt" --record --ai --delete-segments --streamer IShowSpeed --url https://www.youtube.com/@IShowSpeed/live

echo.
echo Pokrenuto. Ovaj prozor mozes zatvoriti.
timeout /t 15
