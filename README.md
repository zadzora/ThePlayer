# ThePlayer

**ThePlayer** je prehrávač videa a hudby pre Windows x64 so slovenským rozhraním. Dokáže vytvoriť slovenské titulky priamo zo zvuku filmu, opraviť časovanie existujúcich titulkov a stíšiť hlasné scény pri večernom sledovaní.

Prepis aj preklad prebiehajú na tvojom počítači. Po úvodnom stiahnutí súčastí funguje prehrávač aj bez internetu a bez účtu.

![Úvodná obrazovka ThePlayer s tlačidlom Otvoriť súbor a ovládaním prehrávania](docs/theplayer.png)

## Spustenie

**Ak už máš zostavený prehrávač**, spusti `ThePlayer.exe`. Priečinok `runtime` nechaj vedľa neho. Obsahuje prehrávacie jadro, kodeky aj oba jazykové modely. Pri prenose na iný počítač skopíruj celý priečinok `ThePlayer`.

**Ak začínaš z GitHubu**, potrebuješ Windows x64, Git a [uv](https://docs.astral.sh/uv/). V PowerShelli spusti tieto príkazy. Ak si si zdrojový kód stiahol ako ZIP, rozbaľ ho, otvor PowerShell v priečinku s `package.ps1` a použi iba posledný príkaz.

```powershell
git clone https://github.com/zadzora/ThePlayer.git
cd ThePlayer
.\package.ps1
```

Skript vytvorí prostredie s Pythonom 3.12, nainštaluje závislosti a spustí `prepare.py`, ktorý stiahne knižnicu libmpv a modely. Samotné modely zaberú približne 1 GB. Po dokončení spusti **`dist\ThePlayer\ThePlayer.exe`**.

Voliteľne môžeš spustiť `.\register-player.ps1`. Pridá prehrávač medzi dostupné aplikácie pre aktuálneho používateľa Windowsu. Predvolenú aplikáciu si vyberieš v nastaveniach Windowsu.

## Film a zvuk

Presuň súbor do okna alebo klikni na **Otvoriť súbor**. Hodiny hore otvoria posledné súbory a umožnia vymazať ich zoznam. V ponuke s posuvníkmi vpravo dole sa vyberá zvuková stopa a rýchlosť.

**Mesiac** zapína nočný režim len pre prehrávané médium. Pravé kliknutie otvorí jeho nastavenia. Ako východisko skús predvolené hodnoty.

- **Strop špičiek −12 dBFS** obmedzí digitálne špičky pred ovládaním hlasitosti. Ak sú hlasné scény stále príliš výrazné, posuň strop doľava, napríklad na −16 dBFS.
- **Vyrovnanie hlasitosti 75 %** zmenší rozdiel medzi šepotom a výbuchom. Ak počuješ neprirodzené kolísanie hlasitosti, hodnotu zníž.
- **Zvýraznenie reči 55 %** posilní odhadovaný hlas v strede stereofónneho zvuku a oblasť dôležitú pre zrozumiteľnosť. Ak sa zosilňuje aj hudba, hodnotu zníž.

Nočný režim prevádza zvuk na stereo. Nedokáže dokonale oddeliť hlas od súbežných efektov. Hlasitosť v miestnosti závisí aj od zosilňovača, reproduktorov a nastavenia Windowsu.

## Titulky

Presuň **SRT, ASS, SSA alebo VTT** do prehrávača spolu s filmom alebo počas prehrávania. Prehrávač vyhľadá aj titulky s rovnakým názvom vedľa filmu, napríklad `Film.srt` či `Film.sk.srt`.

Pôvodné titulky sa zobrazia hneď. Na pozadí sa porovnajú s rečou v zvolenej zvukovej stope. Automatická oprava zvláda časový posun do piatich minút a bežné rozdiely snímkovej frekvencie. Pri slabej zhode ostáva pôvodné časovanie. Odlišný strih filmu, málo dialógov alebo iný dabing môžu výsledok zhoršiť. Cez **CC** môžeš prepnúť späť na originál, vypnúť titulky, upraviť veľkosť a posun alebo zopakovať synchronizáciu.

**Hviezdičky** otvoria AI titulky. Vyber jazyk zvuku alebo automatické rozpoznanie, zvoľ jazyk titulkov a klikni na **Vytvoriť titulky**. Predvolená je slovenčina. Voľba **Pôvodný jazyk** vytvorí iba prepis. Pri dlhších videách sa výsledky dopĺňajú priebežne. Prepnutie filmu alebo zvukovej stopy ukončí aktuálnu úlohu.

AI môže nepresne preložiť vetu alebo meno. Na kompatibilnej grafike NVIDIA sa použije GPU, inak CPU. Posledné úspešné výsledky sú v lokálnej pamäti `%LOCALAPPDATA%\ThePlayer\Captions`. Pri ďalšom otvorení toho istého súboru s rovnakou zvukovou stopou sa obnovia. Externý súbor má pri načítaní prednosť. Na uchovanie vlastnej kópie zvoľ vytvorenú stopu v **CC** a klikni na **Uložiť vytvorené titulky**. Vymazanie histórie nevymaže uložené titulky.

## Ovládanie

| Kláves | Funkcia |
|---|---|
| Ctrl + O | Otvoriť súbor |
| Medzerník | Prehrať alebo pozastaviť |
| ← / → | Posun o 10 sekúnd |
| ↑ / ↓ alebo koliesko | Hlasitosť |
| M | Stlmenie |
| F / Esc | Celá obrazovka / návrat |
| N | Nočný režim |
| C | Ponuka titulkov |
| Ctrl + T | Pridať a synchronizovať titulky |
| [ / ] | Posun titulkov o 0,1 sekundy skôr / neskôr |

## Vývoj a testy

Ak chceš spustiť prehrávač priamo zo zdrojového kódu, v koreňovom priečinku projektu priprav prostredie a stiahni potrebné súčasti. Ak si už spustil `package.ps1`, stačí posledný príkaz.

```powershell
uv venv --python 3.12 .venv
uv pip install -r requirements.txt
.\.venv\Scripts\python.exe prepare.py
.\.venv\Scripts\python.exe player.py
```

Testy overujú časovanie titulkov, načítanie textu v kódovaní Windows-1250 a zvukové filtre. Na zvukový test potrebuješ aj príkaz `ffmpeg` dostupný v `PATH`.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

## Použité súčasti

Prehrávanie zabezpečuje [mpv](https://mpv.io/) s filtrami [FFmpeg](https://ffmpeg.org/ffmpeg-filters.html). Rozhranie používa [PySide6](https://doc.qt.io/qtforpython-6/). Rozpoznanie reči zabezpečuje [faster-whisper](https://github.com/SYSTRAN/faster-whisper) s [Whisper Small](https://huggingface.co/Systran/faster-whisper-small) a Silero VAD. Lokálny preklad používa [M2M-100 418M](https://huggingface.co/mydubber-org/m2m100-418M-ct2-int8) cez CTranslate2.
