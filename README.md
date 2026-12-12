# Matthew — a new homie for Saints Row 2

A fan-made mod that adds **Matthew**, a brand-new homie with his own recorded voice,
his own look, contact photo and HUD picture, and his own custom ride: the Saints Volt.
He doesn't replace anyone: every other homie stays exactly as it is.

Works with the **Steam version** of Saints Row 2 on **Windows**, **Steam Deck** and **Linux** (Proton).

## Features

- **New homie, not a replacement.** Matthew gets his own slot in the homie list and the phone.
- **His own voice.** 89 recorded lines for combat, phone calls, cheering, pain and more, added to
  the game's voice bank without touching anyone else's lines.
- **His own ride: the Saints Volt.** A brand-new purple pickup with a wedge cab, a closed bed cover,
  black titanium rims and its own entry banner. It's a separate vehicle, so the stock Compensator is
  left alone. You can also buy one at **Foreign Power** for $12,000.
- **Safe install.** The installer checks your files first, keeps a backup of everything it changes,
  and the uninstaller puts the game back exactly as it was.

Matthew unlocks together with **Troy** (finish Troy's Fight Club).

## Download

Grab **`Matthew_Homie_Mod.zip`** from the [Releases](../../releases) page.

## Install

**Requirements:** the Steam version of Saints Row 2 with unmodded game files, and about 1.3 GB of free
space (your originals are kept as backups). Close the game first.

### Windows
1. In Steam, right-click Saints Row 2 → **Manage → Browse local files**.
2. Copy the `Matthew_Homie_Mod` folder into that folder.
3. Double-click **`Install Matthew mod (Windows).bat`** and wait for **Done!**

### Steam Deck
1. Switch to **Desktop Mode**.
2. Steam → Saints Row 2 → ⚙️ → **Manage → Browse local files**, and copy `Matthew_Homie_Mod` there.
3. Right-click **`Install Matthew mod (Steam Deck).sh`** → *Run in Konsole*, or open a terminal in the
   folder and run `python3 matthew_installer.py install`.
4. Return to Gaming Mode and play.

### Linux
```sh
cd "<Saints Row 2 folder>/Matthew_Homie_Mod"
python3 matthew_installer.py install
# or point it at the game folder from anywhere:
python3 matthew_installer.py install --game "/path/to/Saints Row 2"
```
Typical game folders: `~/.local/share/Steam/steamapps/common/Saints Row 2`, or
`~/.var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/common/Saints Row 2` (Flatpak).

### Uninstall
Run `Uninstall Matthew mod (Windows).bat`, `Uninstall Matthew mod (Steam Deck).sh`, or
`python3 matthew_installer.py uninstall`.

## What it changes

| File | Change |
|---|---|
| `patch.vpp_pc` | Matthew's character, homie entry, pictures and the Saints Volt are added; everything else is kept |
| `audio.vpp_pc` | 89 voice cues appended to the story voice list |
| `music4.vpp_pc` | 89 recorded clips appended to the story voice bank |
| `voice_pc` | Matthew's voice persona |

Each original is saved as `<file>.before-matthew-mod`.

## Good to know

- The Saints Volt is its own vehicle (`sc_volt`), so every Compensator in the game is back to stock.
- The Volt uses the Compensator's collision and door hinges, so its body can poke slightly into walls.
- Don't run Steam's **Verify integrity of game files** while the mod is installed: it overwrites the
  modded files. If you did, run Uninstall, then Install again.
- Other mods that change `patch.vpp_pc`, the story voice bank, the vehicle list or the dealerships may conflict.

## Changelog

- **1.2** - Matthew now drives the **Saints Volt**, a new standalone purple pickup (also sold at Foreign Power for $12,000). The Compensator goes back to stock.
- **1.1** - Fixed Matthew's left arm disappearing (he now carries an SKR-9 SMG instead of a shotgun). Truck repainted Saints purple with chrome trim and gold rims.
- **1.0** - First release.

## Repository layout

```
Matthew_Homie_Mod/      the mod as players download it
  data/patch_files/     Matthew's files that get added into patch.vpp_pc
  data/                 voice cue list, voice persona, voice bank payload, checksums
  matthew_installer.ps1 Windows installer (PowerShell, no extra software needed)
  matthew_installer.py  Steam Deck / Linux installer (Python 3)
tools/sr2vehicle.py     export / re-import SR2 vehicle meshes (.car_pc + .g_car_pc) as OBJ
docs/images/            screenshots and renders
```

## Credits

- Mod and Matthew's voice: **maaron2122**
- Thanks to the Saints Row 2 modding community, including the
  [Juiced Patch](https://github.com/kobraworksmodding/saints-row-2-juiced-patch) project, whose open
  source code documents the game's audio name map.

## Disclaimer

This is a fan-made mod. It is not affiliated with or endorsed by Volition, THQ Nordic, Deep Silver
or Plaion. Saints Row 2 and its assets belong to their respective owners. You need a legal copy
of the game to use this mod.

The license in [`LICENSE`](LICENSE) covers the original work in this repository (the installers,
tools, Matthew's voice recordings, pictures and truck design). It does not cover Saints Row 2's own
game data; the edited game files in `data/` are provided for modding use only.
