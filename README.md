# Cross Concerto: English Translation

Unofficial English fan patch for the Steam release of **Cross Concerto** (クロスコンチェルト).

> **AI translation notice:** the script was translated by AI (Claude, by Anthropic) using a shared glossary and style guide. Every line passed automated checks, but **nobody has proofread it by hand yet**. Corrections are very welcome; see [Contributing](#contributing).

## For players

1. Download the latest `CrossConcerto_EnglishPatch_*.zip` from [Releases](../../releases).
2. Open the game folder: in Steam, right-click Cross Concerto, then **Manage > Browse local files**.
3. Extract the zip there. `version.dll` and the `_tl` folder should end up next to `CrossConcerto.exe`.
4. Start the game from Steam as usual.

To uninstall, delete `version.dll` and the `_tl` folder. Existing saves keep working.

The patch is made for Steam build **9570828**; a different game version may not work.

### What is translated

| Translated | Still Japanese (image-based) |
|---|---|
| All 215 story scenes (about 24,700 lines), choices, speaker names | Yes/No buttons in dialogs |
| Backlog | Config > System option labels, voice-volume name list |
| Window menu bar, confirmation messages | Save/Load screen buttons and help text |
| Flowchart summaries, dates, node titles | Flowchart sticky-note and "load scenario" buttons |

Style: honorifics are kept (-san, -kun, -senpai, "Nii-san"), and names are in Western order (Satoru Yaegaki).

## Contributing

Translations live in `text_en/<scene>.json`, one file per scene, as a JSON object of `"line key": "English text"`. To fix a line:

1. Find the line in `text_en/`. If you have built the patch yourself, `text/<scene>.json` has the Japanese and Chinese source under the same keys.
2. Follow [glossary/GUIDE.md](glossary/GUIDE.md): names, terms, quotes and ellipses, keeping `\k` / `\x` / `%d;` tokens, a length limit of about 200 characters, and no manual line breaks.
3. Run `python -I tools/check_en.py <scene>` and open a pull request.

Other translatable data:
- `glossary/names.json`: speaker name labels.
- `ui/system_en.json`: menu bar, dialogs, Config text.
- `ui/flowchart_en.json`: Flowchart summaries and labels.

## How it works

The game is KiriKiri Z. Its archives use Hxv4 encryption and RSA signatures, and the exe is wrapped in SteamStub. The patch leaves all of that untouched:

- **`krhook/`** is a `version.dll` proxy that the game loads at startup.
  - It hooks the engine's internal `TVPCreateStream`, so any file whose name exists in `_tl/patch/` is read from there instead of from the archives.
  - It runs `init.tjs` once the game scripts are loaded. That script sets a 33 px, 4-row message window for English and word-wraps English UI text.
  - If a `_tl/dump/` folder exists, it also acts as a dumper. In that mode it reads commands from `_tl/dump/names.txt` and writes the decrypted files that the game itself returns.
- **`tools/`** holds the Python 3 scripts that turn the game's own files plus the translations into `_tl/patch/`.

| Script | Purpose |
|---|---|
| `crawl.py` | Dumps scripts from the running game (follows references from `startup.tjs`) |
| `extract.py` | Exports translatable text from scene files (`*.txt.scn`, PSB format) into `text/` |
| `apply.py` | Writes `text_en` into the scenes with pixel-accurate word wrap, and outputs `patch/*.txt.scn` |
| `uipatch.py` | Patches UI scripts (`patch/*.tjs`) |
| `check_en.py` | Validates translations |
| `psb.py`, `tjs2.py` | PSB and compiled-TJS readers/writers |
| `tjsq.py` | Evaluates TJS in the running game (debugging) |

## Building the patch yourself

The repository contains no game files. You build `patch/` from your own copy of the game.

You need:
- the Steam game
- Python 3.11+
- MSVC with x86 tools, only if you want to rebuild the DLL (`krhook/build.bat`); the release zip contains a prebuilt `version.dll`

Steps:

1. Clone this repo into the game folder as `_tl`:
   ```
   git clone https://github.com/rafi441/cross-concerto-en-translation _tl
   ```
2. Copy `version.dll` (from a release, or built with `krhook/build.bat`) next to `CrossConcerto.exe`, and create an empty folder `_tl/dump`.
3. Start the game from Steam and wait for the title screen. Then run:
   ```
   python -I _tl/tools/crawl.py
   python -I _tl/tools/extract.py
   ```
4. Close the game, then run:
   ```
   python -I _tl/tools/apply.py
   python -I _tl/tools/uipatch.py
   ```
5. Optional: delete `_tl/dump` to switch off the dumper. `apply.py` and `uipatch.py` need it again for later rebuilds.

The game must be closed while you rebuild, because it locks patch files that are in use.

## Disclaimer

This is a non-commercial fan project. It is not affiliated with the game's developer or publisher. You need a legitimate copy of the game. No game files are stored in this repository.
