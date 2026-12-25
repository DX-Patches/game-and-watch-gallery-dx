# Building Game & Watch Gallery DX

The build reads the original ROM, assembles the color engine with RGBDS, turns the game's Super Game Boy data and the designs in `gwg/design/` into palettes, attribute maps, and new tiles, and writes the patched ROM (`gwg1-dx.gbc`) and both patches to `project-data/gwg1/build/`. Run the commands from the repository's root folder.

1. Install [RGBDS](https://rgbds.gbdev.io/) (`rgbasm` and `rgblink`), Python 3, [Pillow](https://python-pillow.org/), and [PyBoy](https://github.com/Baekalfen/PyBoy). The patch was built with RGBDS 1.0.4 and PyBoy 2.9.0.
2. Record what each screen can show. This plays the original game in PyBoy and takes about 9 minutes. Run the five passes one after the other (the last puts the carriage's rocking, when a Toad lands in Fire Modern, on the map, as random play rarely scores):

   ```sh
   python3 gwg/tools/survey.py path/to/rom.gb project-data/gwg1/snapshots menus
   python3 gwg/tools/survey.py path/to/rom.gb project-data/gwg1/snapshots games
   python3 gwg/tools/survey.py path/to/rom.gb project-data/gwg1/snapshots states
   python3 gwg/tools/survey.py path/to/rom.gb project-data/gwg1/snapshots credits
   python3 gwg/tools/survey.py path/to/rom.gb project-data/gwg1/snapshots pieces
   ```

3. Build:

   ```sh
   python3 gwg/build.py path/to/rom.gb
   ```

   Put the ROM's path in quotes if its file name has spaces or parentheses.

The build stops with a list of problems if a design would show wrong pixels in any recorded frame, if two palettes claim the same sprite tile, or if a screen needs more than eight sprite palettes. It also applies each patch to the original ROM and compares the result with the ROM it built. A fresh copy of the repository that follows these steps builds the current ROM byte for byte.
