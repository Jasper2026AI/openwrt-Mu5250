# Pixel cat for the LCD

Sprites for the pixel cat on the LCD (home page, lock screen, charging, speed test, lost mode).

- `cat-orange/*.png`: the orange cat from **Pet Cats Pack** by LuizMelo
  (<https://luizmelo.itch.io/pet-cat-pack>), released under **CC0 1.0** (public domain).
  50 x 50 px cells in one row, the cat facing right, feet on row 32.
- `meow-vfx.png`: the meow sound lines from the same pack (3 frames of 16 x 16), CC0.

`custom-u60/u60_pet_sprites.h` is generated from these files. After changing a PNG, run

    python3 tools/pet-sprites.py

and commit the PNG together with the new header. The build only reads the header.
