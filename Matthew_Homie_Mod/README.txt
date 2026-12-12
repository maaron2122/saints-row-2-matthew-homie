MATTHEW - a new homie for Saints Row 2 (Steam - Windows, Steam Deck and Linux)
==================================================================

Adds Matthew, a brand-new homie with his own recorded voice (89 lines), his own
look, contact photo and HUD picture. He doesn't replace anyone - every other
homie stays exactly as it is.

Matthew drives his own ride, the Saints Volt: a new purple pickup with a wedge cab,
a closed bed cover and black titanium rims. You can buy one too at Foreign Power ($12,000).

  * Unlocks together with Troy (finish Troy's Fight Club activity).
  * Call him from your phone like any other homie.


REQUIREMENTS
------------
  * Saints Row 2, Steam version, with the original (unmodded) game files.
  * About 1.3 GB of free space (your original files are kept as backups).
  * Close the game before installing or uninstalling.


INSTALL - WINDOWS
-----------------
  1. In Steam: right-click Saints Row 2 > Manage > Browse local files.
  2. Copy the whole "Matthew_Homie_Mod" folder into that game folder.
  3. Open the folder and double-click  "Install Matthew mod (Windows).bat".
  4. Wait for "Done!" (about a minute), then press Enter.


INSTALL - STEAM DECK
--------------------
  1. Switch to Desktop Mode.
  2. In Steam: Saints Row 2 > gear icon > Manage > Browse local files.
  3. Copy the "Matthew_Homie_Mod" folder into that game folder.
  4. Open it, right-click "Install Matthew mod (Steam Deck).sh" > Run in Konsole
     (or open Konsole in the folder and type:  python3 matthew_installer.py install).
  5. Wait for "Done!", then go back to Gaming Mode and play.


INSTALL - LINUX
---------------
  Same as Steam Deck: copy the folder into the game folder, open a terminal in it and run
     python3 matthew_installer.py install
  (or: python3 matthew_installer.py install --game "/path/to/Saints Row 2")


UNINSTALL
---------
Run "Uninstall Matthew mod (Windows).bat" or "Uninstall Matthew mod (Steam Deck).sh".
Your original files come back exactly as they were.


WHAT IT CHANGES
---------------
  patch.vpp_pc   Matthew's character, homie entry, pictures and the Saints Volt (added; the rest kept)
  audio.vpp_pc   89 new voice cues appended to the story voice list
  music4.vpp_pc  89 recorded voice clips appended to the story voice bank
  voice_pc       Matthew's voice persona
Each original is saved as  <file>.before-matthew-mod  before anything is replaced.
The installer checks your files first and changes nothing if they aren't the originals.


GOOD TO KNOW
------------
  * The Saints Volt is its own vehicle, so the stock Compensator is left as it was.
  * The Volt uses the Compensator's collision, so its body can poke slightly into
    walls before it touches them.
  * Don't use Steam's "Verify integrity of game files" while the mod is installed -
    it will overwrite the modded files. (If you did, run Uninstall, then Install again.)
  * Other mods that also change patch.vpp_pc, the voice bank, the vehicle list or the
    dealerships may conflict. Install Matthew on a clean game for best results.


CREDITS
-------
Mod and Matthew's voice: maaron2122
