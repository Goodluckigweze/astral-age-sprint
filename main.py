"""Astral Age Sprint entry program.

Copies the entry's 8-still keyframe sheet to the output directory, as the
competition requires. The judge sees this sheet (entry.png) as the video.
"""

import os
import shutil

out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
out = os.path.join(out_dir, "entry.png")
shutil.copyfile(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "keyframes.jpg"),
    out,
)
print(out)
