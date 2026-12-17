#!/usr/bin/env python3
"""Turn a frame sequence from the LCD preview (U60_X_SEQ, see instrument.py) into a GIF.
Usage: make_gif.py <frame_dir> <out.gif> [scale]"""
import sys
from pathlib import Path
from PIL import Image

src, out = Path(sys.argv[1]), Path(sys.argv[2])
scale = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
frames, durs = [], []
for line in (src / "index.txt").read_text().split("\n"):
    if not line.strip():
        continue
    name, ms = line.split()
    im = Image.open(src / name).convert("RGB")
    if scale != 1.0:
        im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    frames.append(im)
    durs.append(max(20, int(ms)))
pal = frames[0].quantize(colors=255, method=Image.MEDIANCUT)
q = [f.quantize(palette=pal, dither=Image.FLOYDSTEINBERG) for f in frames]
q[0].save(out, save_all=True, append_images=q[1:], duration=durs, loop=0, optimize=False, disposal=1)
print(f"{out}: {len(frames)} frames, {sum(durs)/1000:.1f} s")
