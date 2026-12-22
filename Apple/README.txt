MADE OF CODE - Apple
=====================

This folder holds everything that made the apple in the video: the script, the code you saw
typed on the right, and the scripts that build every step.

WHAT YOU NEED
  Blender 4 or newer. It is free: https://www.blender.org  (the code runs without any add-on)

THE QUICK TRY (one picture)
  Open a terminal in this folder and run:

    blender -b -P code.py -- 1280 720 32 apple.png

  (on Windows the program is usually "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
  After a minute or two the picture appears next to the code. The four numbers are: width, height,
  quality (higher = slower and cleaner), and the file name.

CHANGE IT
  Open code.py in any text editor. Change a number, run the same line again, see what changed.
  That is the whole idea of the channel: one number changes the shape, the colour or the light.

FILES
  code.py          the code typed on the screen, as one file
  script.txt       the words spoken in the video
  build_steps/build_states_apple.py
  build_steps/turntable_apple.py
  build_steps/make_plan.py
  build_steps/plan.json   the list of build steps

LICENCE
  The code is free to use, change and share (MIT licence, see LICENSE.txt). Please keep the name
  "Made of Code" if you share it. The music is not included.
