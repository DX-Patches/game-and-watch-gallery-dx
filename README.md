# Game & Watch Gallery DX

A Game Boy Color colorization of *Game & Watch Gallery*, Nintendo's 1997 collection of four Game & Watch games for the Game Boy. The Classic games keep the colors Nintendo made for the Super Game Boy. The rest of the game is recolored in the bright style of *Game & Watch Gallery 2* and *3*, with Mario, Luigi, Peach, Yoshi, Toad, and Donkey Kong Jr. in their own colors. The patched game plays on a Game Boy Color only. This is an IPS and BPS patch for the original ROM.

<p align="center"><img src="gwg/images/title.png" width="320" height="288" alt="The title screen on a lit stage with yellow beams and red curtains: the GAME &amp; WATCH logo in an orange box, orange DX letters with a black outline beside the logo above the TM, a purple GALLERY ribbon, Mario in a red cap and shirt with white gloves, and a green band with PUSH A OR START and the 1997 Nintendo copyright."></p>

## Screenshots

<p align="center">
  <img src="gwg/images/fire_m.png" width="320" height="288" alt="Fire, Modern: Luigi in green and Mario in red on a green field, beside a castle with a red roof and a gold carriage."><br>
  <em>Fire, Modern: Luigi and Mario beside a castle with a red roof.</em>
</p>

<p align="center">
  <img src="gwg/images/octopus_m.png" width="320" height="288" alt="Octopus, Modern: a pink octopus in a blue sea, a gold treasure chest, and Mario and Peach in a boat."><br>
  <em>Octopus, Modern: a pink octopus, a gold treasure chest, and Mario and Peach in a boat.</em>
</p>

<p align="center">
  <img src="gwg/images/oil_m.png" width="320" height="288" alt="Oil Panic, Modern: Mario in red in a cream castle room, and below it Bowser on a gray castle, green Yoshi, Donkey Kong Jr., and Luigi."><br>
  <em>Oil Panic, Modern: Mario in a cream castle room, with Bowser, Yoshi, Donkey Kong Jr. and Luigi below.</em>
</p>

## Patching

1. Find your own copy of the ROM.
   - File: `Game & Watch Gallery (USA) (Rev 1) (SGB Enhanced).gb`
   - CRC32: `9E6CDC96`
   - SHA-1: `4e4da0ed89c2baaed64600f7eaca90aeeadc084e`
2. Download `gwg1-dx.bps` or `gwg1-dx.ips` from the [latest release](https://github.com/DX-Patches/game-and-watch-gallery-dx/releases/latest). Use the BPS patch if your patcher supports it.
3. Apply it with a patcher, such as [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/) in a browser or [Floating IPS](https://github.com/Alcaro/Flips). The BPS patch refuses a ROM that isn't the one above. The IPS patch doesn't check.
4. Check the result. The build names it `gwg1-dx.gbc`. The current build has CRC32 `DD05D851` and SHA-1 `7f4f1b279672e4dda613ea238e0c5c6ea8afc329`.

## Playing

The patched ROM is 512 KB, twice the size of the original, and still uses the MBC1 mapper with its battery save. The patch doesn't touch the save data. It needs a Game Boy Color, or an emulator or flash cart that runs Game Boy Color games. A Game Boy Advance plays Game Boy Color games too.

## Building

To build the patch yourself, see [BUILDING.md](gwg/BUILDING.md).

## Credits

- **Game & Watch Gallery** by Nintendo
- **Game & Watch Gallery 2** and **3** by Nintendo, the Game Boy Color sequels whose style the new colors follow
- **RGBDS** by gbdev, the assembler and linker
- **mGBA** by endrift, the emulator it was tested in
- **PyBoy** by Mads Ynddal, the emulator that records the game's screens and runs the random play

## License

Game & Watch Gallery DX is free software under the [GNU General Public License, version 3 or later](LICENSE).

Game & Watch Gallery DX isn't affiliated with Nintendo.

---

*This project was made with AI assistance. For more information, see [my AI usage statement](https://github.com/cmyksoda/cmyksoda/blob/main/AI_USAGE.md).*
