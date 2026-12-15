# Running Voiceland from source

[← Voiceland](../README.md) · [Guia em português](Guia-PT.md)

For a normal desktop installation use the [release packages](https://github.com/Fradiqueland/voiceland/releases). The Python entry point below is for development. It does not create desktop shortcuts or run the packaged dependency updater.

## Set up the environment

Use Python 3.12, Git, curl and a working graphical desktop. On Linux, Qt needs the system libraries for X11 or Wayland. Allow at least 10 GB of free storage. Use a fresh virtual environment.

```sh
git clone https://github.com/Fradiqueland/voiceland.git
cd voiceland
python -m venv .venv
```

Activate it with `source .venv/bin/activate` in Bash or `.venv\Scripts\activate.bat` in Windows Command Prompt. Then run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python setup_models.py
python -c "from app import engine, cloning, reference_models; cloning.install(engine.ROOT); reference_models.install(engine.ROOT)"
python -m app
```

The downloads include transcription, speaker detection, translation and speech models. By default the development build looks under `models/`. To reuse a local model directory, set `VOICELAND_MODELS` before running the installation commands and keep it set when launching the app. User preferences for the development entry point live under `~/.voiceland`. Recordings and exports use the system Music folder.

## Test a change

Run a focused set of checks with the models available. For headless Linux, set `QT_QPA_PLATFORM=offscreen` first.

```sh
python -m unittest -v test_voiceland.VoicelandTest.test_seek_bar_and_theme test_voiceland.VoicelandTest.test_utterance_numbers test_voiceland.VoicelandTest.test_srt_read_translate_and_synthesize
```

Run `python -m unittest -v` for the full suite. Integration tests can take time and use substantial memory. The [examples](../examples) use fictional speaker labels. Use synthetic data when reporting a problem.

## Where to look

| Task | Files |
| --- | --- |
| Desktop interface and theme | [desktop.py](../app/desktop.py), [theme.py](../app/theme.py), [style sheets](../app/static) |
| Translation and speech | [engine.py](../app/engine.py), [spoken_numbers.py](../app/spoken_numbers.py), [chatter.py](../app/chatter.py) |
| Speaker matching and local profiles | [casting.py](../app/casting.py), [cloning.py](../app/cloning.py), [library.py](../app/library.py) |
| Timed text and exports | [srt.py](../app/srt.py), [transcript.py](../app/transcript.py) |
| First launch and updates | [start.py](../start.py), [setup_models.py](../setup_models.py) |

The [packaging scripts](../packaging) target a prepared Linux build environment with NSIS and platform-specific uv wheels. They use a fixed staging directory at `/tmp/voibuild`. Use a clean, isolated build environment. Do not reuse a staging directory with personal data or previous installation files.

## Third-party notices

Voiceland downloads models separately. Their terms vary by component and voice. In particular, the [Dii European Portuguese model](https://huggingface.co/Phoonnx/pipertts_pt-PT_dii) is listed under CC BY-NC-ND 4.0. Review the applicable licenses before redistribution or commercial use. Public source access does not grant a blanket license for the code, models, branding or recordings.

- Speech and translation use [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), [Argos](https://github.com/argosopentech/argospm-index) and [CTranslate2](https://github.com/OpenNMT/CTranslate2). See the [full component list](Guia-PT.md#componentes-e-licenças) and the model cards in your installation.
- Speech synthesis and voice conversion use [Piper](https://github.com/OHF-Voice/piper1-gpl), [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), [Chatterbox](../app/static/Chatterbox-LICENSE.txt) and [OpenVoice](https://github.com/myshell-ai/OpenVoice).
- Bundled notices cover [DM Sans](../app/static/OFL.txt), [Noto](../app/static/fonts/LICENSE-Noto.txt), [social icons](../app/static/icons/LICENSE.md) and [ICU numeral data](../app/static/numerals-LICENSE.txt).

## Publishing stable downloads

The public download links use `https://raw.githubusercontent.com/Fradiqueland/voiceland/refs/heads/latest/` plus the unchanged filename. Hosting on GitHub means no package upload to the website is required. Use a temporary redirect (HTTP 302) from your own domain. GitHub may cache downloads for a few minutes.

1. Prepare the four desktop packages, the common application update ZIP and two guides listed in [the verification script](../packaging/sync_downloads.py). Keep their filenames unchanged. In a clean directory containing just those seven files, run `sha256sum Voiceland-* > SHA256SUMS.txt` under Linux.
2. Push those eight files as ordinary files at the root of a new `downloads/vX.Y.Z` branch, with no other files. Replace `vX.Y.Z` with the exact release tag. Keep each versioned branch as a snapshot. Do not put binaries on main.
3. Publish the matching stable GitHub Release from the source commit with that tag and mark it as latest. A tag push alone does not publish a release. For releases created by another workflow with the default GITHUB_TOKEN, explicitly dispatch the sync workflow.
4. Check [Update stable downloads](https://github.com/Fradiqueland/voiceland/actions/workflows/stable-downloads.yml). It checks GitHub's latest stable release, validates all seven hashes and advances the entire download branch together. Incomplete builds leave the previous downloads in place. If needed, use **Run workflow** on main after correcting the build, or run `python3 packaging/sync_downloads.py` from the official clone with Git and GitHub CLI authenticated.

Build in a fresh staging directory with the four uv wheels and NSIS. Set `VOICELAND_STAGE` and `VOICELAND_OUT` to override the build directories. Bump VERSION in start.py and the platform metadata in packaging/setup.nsi and packaging/build.py together. The build creates `Voiceland-Update.zip` from the common Python application and resources. The publication job compares it with the portable package and publishes `Voiceland-Update.json` on latest. Clients fetch the ZIP over HTTPS from the exact snapshot commit and check its size and SHA-256 before staging it under the private data directory. The launcher selects the new folder on restart. The original bundle, native launchers, uv and Python runtime stay in place. Changes to those native files still require a platform package. Protect write access to the repository and release branches since the feed is trusted.

The sync script automatically creates `Voiceland-Windows-x64-Setup.zip` from the verified installer, checks the extracted EXE byte for byte and adds the ZIP checksum to `latest/SHA256SUMS.txt`. Keep this generated ZIP out of the versioned snapshot. The portable ZIP is a separate build.

Use version-specific URLs for historical release notes. The permanent links are intended for the website, README and other places where readers expect the newest release.
