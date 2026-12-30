# ThePlayer

ThePlayer is a video and music player for Windows x64. It can turn speech into subtitles, translate them into English or 19 other languages, and sync an existing subtitle file to the dialogue. Night mode softens loud scenes and makes quiet voices easier to hear.

Transcription and translation run on your computer. Once setup is complete, you can watch and generate subtitles offline without an account.

![ThePlayer home screen with the Open file button and playback controls](docs/theplayer.png)

## Getting started

**If you already have the portable app**, open `ThePlayer.exe`. Keep the `runtime` folder next to it. To use the player on another Windows x64 computer, copy the entire `ThePlayer` folder.

**To build from source**, install [uv](https://docs.astral.sh/uv/) and Git, then run these commands in PowerShell. If you downloaded the source ZIP, extract it, open PowerShell in the folder containing `package.ps1`, and run just the last command.

```powershell
git clone https://github.com/zadzora/ThePlayer.git
cd ThePlayer
.\package.ps1
```

The script sets up Python 3.12, installs dependencies, downloads libmpv and the speech and translation models, and builds the app with PyInstaller. The models alone take about 1 GB of disk space. When the build finishes, open **`dist\ThePlayer\ThePlayer.exe`**.

To add ThePlayer to the **Open with** menu for your Windows account, run `.\register-player.ps1` from the project folder. You can choose your default player in Windows Settings.

## Playback

Drop a video or audio file into the window or select **Open file**. Use the clock icon to reopen a recent file or clear the list. Open **Audio and playback** to switch audio tracks or change playback speed.

The controls float over the video. Click the video once to hide the playback controls and again to bring them back. The picture stays the same size, and text subtitles move above the controls while they are visible. The top bar stays visible in normal and maximized windows. Double-click the video or press **F** to toggle full screen. Press **Space** to pause or resume.

Hover over the timeline to see the time, or click to jump to a position. Hold and drag to preview the frame at the selected time. The tooltip shows milliseconds while you drag. When you release the mouse, playback resumes if it was playing or stays paused if it was paused.

![ThePlayer showing a video behind the translucent controls](docs/playback.png)

### Night mode

Select the moon icon or press **N**. Right-click the moon to adjust the sound. These settings affect only the media playing in ThePlayer.

| Setting | Default | When to adjust it |
| --- | --- | --- |
| Peak limit | −12 dBFS | Try −16 dBFS if sudden sounds are still too loud. |
| Volume leveling | 75% | Reduce it if the volume rises and falls unnaturally. |
| Dialogue boost | 55% | Reduce it if music gets louder along with voices. |

Night mode mixes audio down to stereo. It can emphasize voices but cannot fully separate them from music or effects. The peak limit applies before the volume control. Your Windows volume, speakers, and amplifier also affect how loud the sound is in the room.

## Subtitles

### Sync an existing file

Drop an **SRT, ASS, SSA, or VTT** file into the player with your video or during playback. ThePlayer also looks for matching files beside the video, such as `Movie.srt` or `Movie.en.srt`.

The original subtitles appear immediately. In the background, ThePlayer compares their timing with speech in the selected audio track. It can correct offsets of up to five minutes and common frame rate differences. If a single adjustment does not work, ThePlayer checks other subtitle files named for the video. It can use their timing when every line matches in order and the audio confirms the match. Otherwise, it keeps the original timing. Different cuts, dubbed audio, and sparse dialogue can reduce accuracy.

Open **CC** to switch tracks, turn subtitles off, adjust size or delay, or sync again.

In **CC → Subtitle track**, select **×** beside an AI or synced track to delete its cached copy. Deleting the active track turns subtitles off. If you delete a synced copy, the player keeps the original timing for that file until you choose **Sync again**. Embedded tracks, original files and copies you saved yourself are preserved.

### Generate and translate subtitles

1. Open a file and select the sparkles icon for **AI subtitles**.
2. Leave **Source** on **Auto · subtitles first** to use an added file or a matching SRT, ASS, SSA or VTT file. If none are readable, ThePlayer tries embedded text tracks and finally speech recognition. You can also select a specific file, embedded track or **Audio only**.
3. Leave **Source language** on **Detect automatically** or pick the language of the chosen source. Detection uses language tags and an offline text detector for untagged subtitles.
4. Choose a subtitle language. English is the default. Select **Original language** to skip translation.
5. Select **Generate subtitles**. Open **CC** and choose **Save generated subtitles** to keep a separate copy.

Translation keeps the source cue times, including corrections on a selected synced track. Starting translation while sync is still running cancels sync and uses the original timing. ThePlayer can join a sentence split over adjacent cues and tries to preserve English names, especially names following titles such as Dr. A written source helps distinguish words that sound alike, such as “sun” and “son”.

Switching files or audio tracks cancels the current job. ThePlayer uses a compatible NVIDIA GPU when available and otherwise runs on the CPU. Review generated text for errors, especially names and translations.

ThePlayer caches results in `%LOCALAPPDATA%\ThePlayer\Captions` and restores them when you reopen the same file with the same audio track. External subtitle files take priority. Clearing recent files leaves cached subtitles in place.

## Keyboard shortcuts

| Key | Action |
| --- | --- |
| Ctrl + O | Open a file |
| Space | Play or pause |
| ← / → | Seek backward or forward 10 seconds |
| ↑ / ↓ or mouse wheel | Adjust volume |
| M | Mute or unmute |
| F / Esc | Toggle full screen or exit full screen |
| N | Toggle Night mode |
| C | Open subtitle settings |
| Ctrl + T | Add and sync subtitles |
| [ / ] | Show subtitles 0.1 seconds earlier or later |

## Development and tests

To run from source without creating an executable, use the commands below. If you already ran `package.ps1`, only the final command is necessary.

```powershell
uv venv --python 3.12 .venv
uv pip install -r requirements.txt
.\.venv\Scripts\python.exe prepare.py
.\.venv\Scripts\python.exe player.py
```

The tests cover playback controls, language preferences, subtitle timing, cached track names, Windows-1250 decoding, and audio filters. The audio test requires the `ffmpeg` command on your `PATH`.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

## Components

- [mpv](https://mpv.io/) handles playback and [FFmpeg](https://ffmpeg.org/ffmpeg-filters.html) provides audio filters.
- [PySide6](https://doc.qt.io/qtforpython-6/) provides the desktop interface.
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) uses [Whisper Small](https://huggingface.co/Systran/faster-whisper-small) for transcription and Silero VAD for speech detection.
- [M2M-100 418M](https://huggingface.co/mydubber-org/m2m100-418M-ct2-int8) runs through CTranslate2 for offline translation.
- [langdetect](https://pypi.org/project/langdetect/) identifies the language of untagged subtitles locally.
