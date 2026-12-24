# Auto Clipper

Od dugih streamova, VOD-ova i podcasta automatski radi gotove **Shorts / TikTok / Reels** clipove,
čak i **dok stream još traje**.

Sam pronađe trenutke vrijedne clipanja (skokovi zvuka i hype u chatu), reže ih tako da vrhunac dođe rano
i montira ih: vertikalno 9:16 s mutnom pozadinom, titlovi riječ po riječ, hook traka, zoom u vrhuncu,
traka napretka i credit. Po želji AI napiše hook i naslov, a tvoj klonirani glas izgovori hook.

Nastao je za jednu nišu (streameri koji igraju GTA VI), a sad je općenit: sve što je vezano uz nišu
nalazi se u **profilu** (`profiles/*.json`).

```
stream / VOD / podcast ──► trenuci (zvuk + chat) ──► filter (alerti, nema reakcije, crni ekran)
        ──► pametno rezanje (vrhunac u prvih ~12 s) ──► montaža (titlovi, hook, zoom) ──► .mp4 + naslov/opis
```

## Brzi početak

Treba **Python 3.9+** i **ffmpeg** (s `ffprobe`) u PATH-u.

macOS: obični Homebrew `ffmpeg` nema libass/freetype pa titlovi padaju. Koristi `brew install ffmpeg-full` i
`export PATH="$(brew --prefix ffmpeg-full)/bin:$PATH"`. Dok snimaš live, ne zatvaraj poklopac MacBooka.

```bash
pip install -r requirements.txt          # sve je opcionalno, vidi tablicu
python clipper.py moj_stream.mp4         # → clips/ s .mp4 + .txt (naslov, opis) + .json
python clipper.py https://www.youtube.com/watch?v=...  --streamer "Ime kanala"
python clipper.py vod.mkv --profile podcast --mode crop --count 5
python clipper.py vod.mkv --dry-run      # samo ispiše pronađene trenutke
```

| Opcionalni paket | Što dobiješ |
|---|---|
| `faster-whisper` | titlovi, pametno rezanje po rečenicama, filteri (alerti za donacije, „streamer ne reagira") |
| `anthropic` + `ANTHROPIC_API_KEY` | `--ai`: hook, naslov, ocjena teme 1–10, oznake spoiler / dosadno / nije na temi (~0,5 centa po clipu, ograničeno s `--ai-budget`) |
| `streamlink` | `live.py --record`: izravno snima Twitch / YouTube / Kick, bez reklama |
| `yt-dlp` | umjesto datoteke možeš dati link |
| F5-TTS (`requirements-voice.txt`, zasebni venv) | tvoj klonirani glas čita hook (`add_voice.py`, `voice.py`) |

I bez ijednog od njih radi: detekcija trenutaka po zvuku, rezanje i vertikalna montaža.

### AI ključ (`--ai`)
1. `pip install anthropic`
2. Napravi API ključ na console.anthropic.com i postavi ga: `setx ANTHROPIC_API_KEY "tvoj-ključ"`, pa otvori novi terminal.
3. Dodaj `--ai`. Trošak po pokretanju ograničava `--ai-budget` (default $0.75).

## Live: clipovi dok stream traje

```bash
python live.py kaicenat --dir recordings/kai --record --ai --streamer "Kai Cenat"
python live.py speed --dir recordings/speed --record --url https://www.youtube.com/@IShowSpeed/live
```

Snima segmente od 10 minuta i bilježi Twitch chat. Iz svakog segmenta dobiješ do `--per-segment` gotovih
clipova u `<dir>/clips`. Ako stream nije uživo, čeka ga. Računalo ne ide u sleep, a po mapi radi samo jedan proces.

Na Windowsu su tu gotove skripte za GTA VI postav: `START_GTA6.bat`, `MAKE_TOP5.bat`, `MAKE_LONG_VIDEO.bat`
i `MAKE_VOICE.bat`. Same postavljaju profil `gta6`. Za drugu nišu kopiraj skriptu i promijeni
`CLIPPER_PROFILE` i imena streamera.

## Ostali alati

| Skripta | Što radi |
|---|---|
| `compile.py clips/ --top 5 --voice uvod.m4a` | vertikalni „TOP 5" s odbrojavanjem i tvojim glasom na početku |
| `longform.py --hours 12 --count 12` | dugi 16:9 video od najboljih live trenutaka + poglavlja + thumbnail |
| `upload_prep.py upload/ clip.mp4` | ponovno kodira ispod ~9,5 MB (za alate za upload s ograničenjem veličine) |
| `add_voice.py clip.mp4` | dodaje hook tvojim kloniranim glasom na gotov clip |
| `chat_logger.py` / `recorder.html` | zasebno bilježenje Twitch chata / snimanje taba u pregledniku |

## Profili

Profil je mala JSON datoteka. Postavljaš samo ključeve koje želiš promijeniti, a ostali dolaze iz
zadanih vrijednosti u `clip_profile.py`.

```json
{
  "name": "Clipovi kuhanja",
  "content": "livestreams of a chef",
  "subject": "cooking live",
  "title_suffix": "#cooking",
  "hashtags": ["#cooking", "#food", "#shorts"],
  "title_examples": ["Chef nearly burns the kitchen down 😭"],
  "topic_guide": "HIGH (8-10): disasters, plating reveals, taste-test reactions. LOW (1-3): waiting, shopping lists.",
  "on_topic": "cooking",
  "disclaimer": "Fan channel."
}
```

Biraš ga s `--profile kuhanje` (datoteka u `profiles/`), `--profile putanja/do/datoteke.json` ili varijablom
`CLIPPER_PROFILE`. Uz program dolaze `default`, `gta6` i `podcast`. Tipfeler u imenu ključa javlja grešku,
ne ignorira se potiho.

Glavna polja:
- `content` / `subject`: što AI treba znati o clipovima
- `title_suffix`, `hashtags`, `credit`, `disclaimer`: pakiranje za upload
- `title_examples`: primjeri dobrih naslova za AI
- `topic_guide`: što je u toj niši klikabilno
- `on_topic`: AI preskače clipove koji nisu o tome
- `pronunciations`: ispravke izgovora za klonirani glas
- `compilation_title`, `longform_*`: tekstovi za Top N i dugi video

AI hookovi i naslovi pišu se na jeziku iz polja `language` (zadano engleski).

## Što čini clipove uspješnima (naučeno iz prave analitike)

* **Vrhunac rano.** Clipovi s vrhuncem na 20.–26. sekundi od 30 izgubili su ~70 % gledatelja koji su
  prešli dalje. Pametno rezanje sad kreće najviše 12 s prije vrhunca (`LEAD_MAX` u `editor.py`), a ostatak je reakcija.
* **Konkretna tema u naslovu** („got BRICKED after Lucia changed her outfit") bolja je od „can't believe this
  moment". AI svakom clipu daje ocjenu `topic`, pa objavljuješ najjače.
* **Nije svaki glasan trenutak dobar trenutak:** alerti za sub/donacije, BRB/loading ekrani i glazba bez reakcije
  se preskaču. Psovke se maskiraju u naslovu i hooku (titlovi ostaju doslovni).
* **Autorska prava:** radio ili glazba iz igre okidaju Content ID. Uploadaj kao privatno, pričekaj da provjere
  završe, pa tek onda zakaži objavu.

## Prije uploada (checklista)
- [ ] Pogledaj clip: algoritam i AI ne razumiju kontekst
- [ ] Svira li glazba ili radio? Ako da, očekuj Content ID claim
- [ ] Spoiler? (`SPOILER_` u imenu datoteke) Ne u hooku ni u thumbnailu
- [ ] Credit u opisu (već je u `.txt` uz clip)
- [ ] Isti 9:16 MP4 ide na Shorts, TikTok i Reels

## Iskreno o „reused content"
To nije kazna, nego razlog da te YouTube ne primi u monetizaciju, a odlučuje čovjek koji gleda cijeli kanal.
Sami auto-clipovi (čak i s titlovima) često nisu dovoljni. Pomažu **compilationi s tvojim glasom**, rangiranje
i usporedbe te vlastiti naslovi. Trikovi poput zrcaljenja slike ne pomažu, a skrivanje od Content ID-a krši
YouTubeova pravila.

## Testovi

```bash
pip install pytest
python -m pytest -q
```

Unit testovi pokrivaju detekciju trenutaka, ocjenu chata, pametno rezanje, titlove, filtere, profile,
AI pakiranje (s lažnim klijentom, bez troška) i rukovanje live segmentima. End-to-end test s ffmpegom renderira
clipove i compilation iz sintetičkog streama. CI ih pokreće na Linuxu i Windowsu.

## Napomene

* Clipaj odgovorno: navedi autore (program to radi sam), poštuj pravila platformi i pravila clipanja svakog
  streamera (neki ih izričito dopuštaju ili imaju plaćene clipping programe).
* Mapa `voice/` (tvoje glasovne snimke) je u `.gitignore`. Nikad je ne commitaj.
* Licenca: MIT (vidi [LICENSE](LICENSE)). English: [README.md](README.md).
