#!/bin/bash
# Steam Deck / Linux: installs the Matthew homie mod. Run from Desktop Mode.
cd "$(dirname "$0")"
python3 matthew_installer.py install
read -p "Press Enter to close"
