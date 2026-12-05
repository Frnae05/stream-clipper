# GTA VI Stream Clipper

> **Najbrže:** dvoklik na `START_GTA6.bat` (snima Kaija, Speeda i Ludwiga), navečer dvoklik na `NAPRAVI_TOP5.bat`. Prvo pročitaj `JUTRO_PROCITAJ.md`.
> AI trošak je ograničen na $0.75 po prozoru (`--ai-budget`).

Snima streamove → sam pronađe najbolje trenutke → napravi montirane vertikalne Shorts/TikTok/Reels clipove (1080×1920) **dok stream još traje** → spaja najbolje u „Top 5" compilation s tvojim glasom.

## Instalacija (jednom)
```
pip install faster-whisper streamlink
pip install anthropic          # samo ako želiš AI hookove/naslove (--ai)
```
ffmpeg i Python već imaš.

## Koga snimati (lansiranje 18./19. 11.)
| Streamer | Platforma | Kad | Napomena |
|---|---|---|---|
| Kai Cenat | Twitch + YouTube | 18. 11. 20:00 ET (19. 11. 02:00 kod nas) | cijela igra do 100 %, maraton |
| IShowSpeed | YouTube | 18. 11. 21:00 ET (03:00 kod nas) | ~10 h dnevno |
| Ludwig | Twitch | lansiranje | non-stop maraton, opušten tempo |
| CORE (Lacy, Jasontheween, Marlon, Stable Ronaldo…) + Clix | Twitch/Kick | od 19. 11. | grupni maraton iz Miamija – puno kaosa = puno clipova |
| DDG | Kick | lansiranje | prvi maraton na Kicku |
| Michou | Twitch (FR) | 18. 11. 12:00 | francuska publika – manja konkurencija |
| YouTube 24h event (Caylus, Jelly, Zhong & Kat, Rivers, Jake Baldino, Cinna) | YouTube | od 19. 11. 06:00 kod nas | službeni event |
| xQc | Twitch | nije potvrđeno | provjeri na dan |

Rasporedi se mijenjaju – provjeri X/Twitch svakog streamera na dan. **Prvo provjeri pravila clipanja** svakog streamera (neki ih eksplicitno dopuštaju ili imaju plaćene clipping programe).

## LIVE način – preporučeno (izravno snimanje)
Jedan terminal po streameru, može se pokrenuti **prije** nego stream krene (čeka ga):
```
python live.py kaicenat --dir D:\gta\kai --record --streamer "Kai Cenat"
python live.py ludwig --dir D:\gta\ludwig --record --streamer Ludwig
python live.py speed --dir D:\gta\speed --record --streamer IShowSpeed --url https://www.youtube.com/@IShowSpeed/live
python live.py ddg --dir D:\gta\ddg --record --streamer DDG --url https://kick.com/ddg
```
- Twitch: snima i chat (najbolji signal). YouTube/Kick: samo zvuk.
- Clipovi stižu u `<dir>\clips\` ~10 min nakon trenutka. Uz svaki: `.txt` (naslov + opis s creditom) i `.json`.
- Ctrl+C za kraj. 1080p = ~3 GB/h po streameru → `--delete-segments` štedi disk.
- 3+ streamera odjednom zna opteretiti laptop (Whisper + render). Ako kasni: `--whisper-model base` ili `--quality 720p60`.

Stari način preko `recorder.html` (snima tab u Chromeu) i dalje radi – bez `--record`.

## Compilation s tvojim glasom (važno za monetizaciju)
Snimi 5–10 s na mobitel („Ovo su 5 najluđih reakcija na GTA 6 danas, broj 1 je nevjerojatan"):
```
python compile.py D:\gta\kai\clips D:\gta\ludwig\clips D:\gta\speed\clips --top 5 --voice intro.m4a --out top5_dan1.mp4
```
Uzme najbolje clipove svih streamera (bez spoilera), svaki skrati na 12 s oko vrhunca (`--max-each`), složi #5 → #1 s velikim brojevima i imenom streamera, tvoj glas kao uvod. Top 5 ≈ 1 min.

Pojedinačni clipovi: 12–30 s (pametno rezanje).

## Što montaža radi
- **Pametno rezanje:** clip počinje s početkom misli prije akcije i završava na reakciji („payoff"). Mrtvo vrijeme se izbacuje, clipovi su 12–40 s.
- **Hook na vrhu cijeli clip:** s `--ai` Claude napiše opisni hook („1V1 CLUTCH TO WIN THE ROUND"). Bez toga ide najjača rečenica streamera.
- Titlovi riječ po riječ, zoom u vrhuncu, progress bar, credit (`twitch.tv/…`, `youtube.com/@…`, `kick.com/…`).
- **Filter:** preskače zahvale za sub/donaciju i trenutke bez reakcije streamera. S `--ai` preskače i reklame i dosadne dijelove.
- **Spoileri (`--ai`):** datoteka dobije prefiks `SPOILER_`. Prvih dana ih ne objavljuj ili ih jasno označi; Rockstar agresivno skida spoilere priče.

### AI hookovi (`--ai`), opcionalno ali najviše pomaže pregledima
1. `pip install anthropic`
2. Napravi API ključ na console.anthropic.com i postavi ga: `setx ANTHROPIC_API_KEY "tvoj-ključ"` (pa otvori novi terminal)
3. Dodaj `--ai`. Koristi Claude Opus 5.5 i stoji ~1–2 centa po clipu.

## Prije uploada (checklista)
- [ ] Pogledaj clip – AI/algoritam ne razumije kontekst
- [ ] **Svira li radio iz igre?** Pjesme su licencirane → Content ID claim. Preskoči ili izreži.
- [ ] Spoiler? Ne u hooku ni u thumbnailu
- [ ] Credit u opisu (već je u `.txt`)
- [ ] Isti 9:16 MP4 ide na Shorts, TikTok i Reels (Reels/TikTok: drži ispod 60 s za najbolji doseg)

## Opcije
| Opcija | Što radi |
|---|---|
| `--record` / `--url` / `--quality` | izravno snimanje (live.py) |
| `--ai` | Claude hook + naslov + spoiler/dosadno |
| `--per-segment 3` | više clipova po segmentu (live, default 2) |
| `--count 20` | više clipova (clipper.py, default 10) |
| `--threshold 2.5` | strože (manje, bolji clipovi); `1.0` = više kandidata |
| `--min-words 6` | streamer mora više pričati oko vrhunca (default 4) |
| `--fixed-length` + `--length 35` | bez pametnog rezanja |
| `--mode crop` | full-screen sredina umjesto mutne pozadine |
| `--banner "TEKST"` | vlastiti hook za sve clipove |
| `--whisper-model base` | brže, lošiji titlovi |
| `--no-filter` / `--no-captions` / `--no-zoom` / `--raw` | isključi dijelove |
| `--delete-segments` | live: briše obrađene segmente |
| `--chat-delay 8` | ako clipovi počinju prekasno/prerano |

## Kako odlučuje što je zanimljivo
- **Zvuk:** nagli skok glasnoće iznad uobičajene razine (vika, smijeh, eksplozije).
- **Chat:** koliko je puta aktivniji nego inače, uključujući KEKW, LUL, OMEGALUL, CLIP i ???. Gleda najjaču reakciju u ~10 s nakon trenutka.
- **Provjera:** Whisper posluša vrhunac i preskače alerte/zahvale i trenutke bez reakcije.

## Iskreno o „reused content"
To nije kazna, nego razlog da te YouTube ne primi u monetizaciju. O tome odlučuje čovjek koji gleda cijeli kanal. Sami auto-clipovi (čak i s titlovima) često nisu dovoljni. Što pomaže: **compilationi s tvojim glasom**, rangiranje i usporedbe („kako su Kai, Speed i Ludwig reagirali na isti trenutak"), vlastiti naslovi. Trikovi poput zrcaljenja slike ne pomažu, a skrivanje od Content ID-a krši YouTubeova pravila.
