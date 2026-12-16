Cross Concerto - English Patch v1.0
===================================

Unofficial fan English patch for the Steam version of Cross Concerto.
Made for Steam build 9570828 (October 2024). A different game version may not work.


WHAT IS TRANSLATED
------------------
- All story scenes (215 scenes, about 24,700 lines): narration, dialogue, choices
- Speaker names
- Backlog
- Window menu bar (File / Screen / Control / Text / Help)
- Confirmation dialog messages (save, load, return to title, and so on)
- Flowchart: scene summaries, dates and node titles

Still in Japanese (these are images, not text):
- The Yes/No buttons in dialogs
- Option labels on the Config > System tab and the character names in the voice volume list
- Buttons and help text on the Save/Load screen
- The sticky-note buttons and the "load scenario" button in the Flowchart


ABOUT THE TRANSLATION
---------------------
The script was translated by AI (Claude, by Anthropic) using a shared glossary
and style guide, and every line passed automated checks for completeness and
formatting. It has NOT been proofread by a human. Expect occasional mistakes;
corrections are welcome.

Style: honorifics are kept (-san, -kun, -senpai, "Nii-san"), and names are in
Western order (Satoru Yaegaki).


INSTALL
-------
1. Find the game folder: in Steam, right-click Cross Concerto > Manage >
   Browse local files. It is the folder that contains CrossConcerto.exe.
2. Extract this archive into that folder. Afterwards you should have:
       CrossConcerto.exe
       version.dll        <- from this patch
       _tl\               <- from this patch
3. Start the game from Steam as usual. The text is English whatever language is
   selected in the game. Voices stay Japanese.

Existing save files keep working.


UNINSTALL
---------
Delete version.dll and the _tl folder from the game folder.


NOTES
-----
- The game's own archives are not modified. version.dll is loaded by the game
  and makes it read the translated files from the _tl\patch folder instead.
- Some antivirus programs flag DLLs like this one because they hook into a
  running game. The full source code is published with the patch.
- If a Steam update changes the game, the patch may stop working until it is
  updated. "Verify integrity of game files" does not remove the patch.
- To make the English text fit, the message window uses a slightly smaller font
  (4 lines instead of 3).
