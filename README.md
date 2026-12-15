![Voiceland • Local AI dubbing for 12 languages, illustrated with a Portuguese interview translated into English](docs/images/voiceland.png)

<p align="center">
  <a href="#download"><b>Download</b></a> &nbsp; · &nbsp;
  <a href="#your-first-dub">Quick start</a> &nbsp; · &nbsp;
  <a href="docs/Guia-PT.md">Português</a> &nbsp; · &nbsp;
  <a href="https://raw.githubusercontent.com/Fradiqueland/voiceland/refs/heads/latest/Voiceland-Tutorial.pdf">PDF in 10 languages</a> &nbsp; · &nbsp;
  <a href="docs/Development.md">From source</a>
</p>

**Voiceland** is a free desktop app for translating speech, dubbing interviews and turning subtitles into narration. Give each speaker a voice, replay individual lines and export a synchronized **48 kHz, 24-bit stereo WAV** alongside your subtitles. After setup, your recordings are processed locally, even offline.

## Download

Choose your platform below. These links download files directly from the [latest stable build](https://github.com/Fradiqueland/voiceland/tree/latest).

| Platform | Package | Getting started |
| :--- | :--- | :--- |
| **Windows** | [Installer ZIP ↗](https://raw.githubusercontent.com/Fradiqueland/voiceland/refs/heads/latest/Voiceland-Windows-x64-Setup.zip) · [EXE ↗](https://raw.githubusercontent.com/Fradiqueland/voiceland/refs/heads/latest/Voiceland-Windows-x64-Setup.exe) | Windows 10 or 11, x64. If you chose the ZIP, extract it first. Run `Voiceland-Windows-x64-Setup.exe`. |
| **Windows Portable** | [Download ZIP ↗](https://raw.githubusercontent.com/Fradiqueland/voiceland/refs/heads/latest/Voiceland-Windows-x64-Portable.zip) | Extract the whole folder, then open `Voiceland.exe`. Keep the Data folder with it. |
| **Linux** | [Download tar.gz ↗](https://raw.githubusercontent.com/Fradiqueland/voiceland/refs/heads/latest/Voiceland-Linux-x86_64.tar.gz) | x86-64, glibc 2.34+, curl and a desktop session. Extract and run `./Voiceland.sh`. |
| **Mac Universal** | [Download ZIP ↗](https://raw.githubusercontent.com/Fradiqueland/voiceland/refs/heads/latest/Voiceland-macOS-Universal.zip) | Intel and Apple silicon, macOS 14+. Move the app to Applications and open it. |

**First launch** requires internet for the runtime, dependencies and AI models. Allow at least 10 GB of free storage. High fidelity works best with 16 GB of RAM or more. The packages are unsigned and the Mac build is not notarized. Check the [SHA-256 hashes](https://raw.githubusercontent.com/Fradiqueland/voiceland/refs/heads/latest/SHA256SUMS.txt) before installing.

[Release notes](https://github.com/Fradiqueland/voiceland/releases/latest) · [Individual guides and SRT examples](https://raw.githubusercontent.com/Fradiqueland/voiceland/refs/heads/latest/Voiceland-Guides-10-Languages.zip)

## Your first dub

1. Choose **Try a sample conversation** to load the 11-second Portuguese dialogue.
2. Select English as the target and click **Translate audio**.
3. Choose **Edit voices and timing** to check who says each line. Assign one voice to the interviewer and another to the guest.
4. **Listen to translation**, then **Save audio**. Export a timed SRT separately. For video, add the WAV to your editing timeline alongside the original picture, music and effects.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/editor-dark.png">
  <img alt="Voiceland editor showing two speakers, Portuguese dialogue and an English translation with editable start and end times" src="docs/images/editor.png" width="100%">
</picture>

<details>
<summary><b>Explore the light and dark themes</b></summary>

| Import a recording | Review the dialogue |
| :---: | :---: |
| [![Home in light mode](docs/images/home.png)](docs/images/home.png) | [![Editor in light mode](docs/images/editor.png)](docs/images/editor.png) |
| [![Home in dark mode](docs/images/home-dark.png)](docs/images/home-dark.png) | [![Editor in dark mode](docs/images/editor-dark.png)](docs/images/editor-dark.png) |

</details>

## Choose your starting point

| Start with | What you can do |
| :--- | :--- |
| **Audio or video** | Record with pause and resume, or open MP3, WAV, MP4, M4A, OGG, FLAC or WebM. Review automatic speaker assignments before exporting. |
| **Timed subtitles** | Open a [two-speaker SRT](examples/Voiceland-EN.srt), choose **View subtitle and audio options** and keep each line inside its time window. |
| **A script** | Paste text or load a TXT file. Select **Read as written** for narration or choose a source language to translate. |
| **Your voice** | Record a clean reference or open an audio sample. Preview the voice in the target language before assigning it. |

Choose from **20 built-in voices**, adjust speed and pitch, and compare CPU and compatible GPU decoding in High fidelity mode. Keep speed at 1.00× to match a video. Shorten rushed lines and listen again. Export text as SRT, TXT, Markdown, PDF or CSV.

## Languages

The interface and voice language are independent. Open a sample below to see how speaker names and timestamps work.

[English](examples/Voiceland-EN.srt) · [Português](examples/Voiceland-PT.srt) · [Español](examples/Voiceland-ES.srt) · [Français](examples/Voiceland-FR.srt) · [हिन्दी](examples/Voiceland-HI.srt) · [العربية](examples/Voiceland-AR.srt) · [中文](examples/Voiceland-ZH.srt) · [বাংলা](examples/Voiceland-BD.srt) · [Русский](examples/Voiceland-RU.srt) · [Bahasa Indonesia](examples/Voiceland-ID.srt)

Audio also supports **Deutsch** and **Italiano**. Choose **PT-PT** or **PT-BR** for Portuguese output.

## What changed in 1.2.23

- **Update Voiceland** from the banner when a new stable version is available. The app checks at launch and every six hours while open. Click **Restart now** after saving your work, or reopen it later. Component updates remain separate.
- **Upgrading from 1.2.22 or earlier?** Install this version once from the [download table](#download). For Windows Portable, close the app and extract over the existing installation, keeping the Data folder.
- A temporary GPU failure now triggers a fresh comparison on the next high-fidelity job after reopening. CPU mode still respects your choice.
- European Portuguese speech has clearer consonant clusters in words such as *fotograma*, *três* and *brisa*. Check each voice before exporting.

## Also available since 1.2.22

- Click or drag the playback marker, even when paused. With the bar focused, use the arrow keys to move five seconds.
- Switch between light and dark themes with the moon or sun next to the logo.
- Hear numbers as words while keeping digits in subtitles. Check dates, names and codes before sharing.
- Use the updated European Portuguese pronunciation and find Bengali under **BD**.
- Open **Saved files** to manage uploads, exports and cloned voices separately.

> [!IMPORTANT]
> Save your work before closing. Optional cleanup can move older recordings and exports in the two work folders to the Trash. It skips voice profiles and ZIP packs. Keep important recordings elsewhere.

## Privacy and permissions

Only clone your own voice or voices you have permission to reproduce. Tell listeners when voices are synthetic. Profiles can contain a short recording and are stored locally without additional encryption. Keep them private.

Voiceland checks GitHub for application updates and PyPI for component updates. Audio processing runs on the computer. Do not attach real recordings or voice profiles to [public issues](https://github.com/Fradiqueland/voiceland/issues).

The software is free to download. Third-party components and voices have separate terms. Check the [model and asset notices](docs/Development.md#third-party-notices) before redistribution or commercial use.

---

<p align="center">Created by <a href="https://antoniofradique.net"><b>Antonio Fradique</b></a> &nbsp; · &nbsp; <a href="https://github.com/Fradiqueland/voiceland/issues">Report a problem</a></p>
