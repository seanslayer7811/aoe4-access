# AoE4 Access: radial menu reader

Speaks Age of Empires IV's controller radial menus (build, train, research, abilities,
government, site menu and the rest), which the game's own UI Narration does not read.

## Use

1. Start `run_reader.cmd` (it needs Python 3 with the packages listed below).
2. Play with the controller. Open a radial menu and move the stick: the highlighted
   item's name and its costs are spoken. With nothing highlighted, the menu's name is
   spoken.
3. Close its window to stop it.

It speaks through NVDA when NVDA is running, otherwise through a Windows voice.

## How it works

`helper\radial_reader.py` runs beside the game and never touches it. While the controller
is in use, it reads the middle of the game window with Windows' own text recognition. The
radial menu shows the highlighted item's name and costs there. When the text changes,
it is spoken. Nothing is injected and no game file is changed.

Costs are read as plain numbers for now; the resource icons next to them are not
recognised.

### Tuning

- `run_reader.cmd --save` keeps a picture of every new reading in `helper\debug`.
- Every spoken line is logged to `helper\radial_reader.log`.
- `helper\config.json` (optional) can override the defaults in `radial_reader.py`:
  - `area`: the part of the screen read, in 1920x1080 units around the window centre;
  - `interval`: time between readings;
  - `active_seconds`: how long after controller input it keeps reading;
  - `scale`: how much the picture is enlarged before recognition.

Packages: `mss`, `numpy`, `opencv-python`, `pywin32`, `winrt-Windows.Media.Ocr`,
`winrt-Windows.Graphics.Imaging`, `winrt-Windows.Storage.Streams`
(`winrt-Windows.Foundation` comes with them).

## Why not inside the game

The first attempt added narration to the game's own radial menu file
(`ui/hud/controls/relicradialmenu.xaml`), so the game's narrator would speak it. The
game refuses every way of loading a changed file:

- Its archives are signed. The signature covers the list of files and their hashes. A
  changed `UI.sga` counts as corrupt: the main menu stays blank and the game asks Steam
  to re-download the file.
- The released game ignores loose data folders added to `RelicGame.module`.
- Mod packs are checked as they load, and UI files are not allowed in them.
- The anti-tamper system blocks injected DLLs.

`restore.cmd` undoes anything the earlier versions (0.1 to 0.3) left in the game folder.
Steam's "Verify integrity of game files" does the same.

## Tools (research)

- `tools\sga.py`: list or extract SGA v10 archives.
- `tools\patch_xaml.py`: the XAML change that was tried.
- `tools\sga_replace.py`: rebuild an archive with replaced files (the game refuses it).
- `tools\install.py`: the loose-folder attempt; `restore` cleans up.
- `tools\pdbsyms.py`, `tools\disasm.py`, `tools\xref.py`: helpers for reading the game's code.
