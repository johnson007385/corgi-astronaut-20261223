# Zero-G Ramen Slurp

A cheerful corgi astronaut floats beside a spacecraft window over Earth,
slurping instant ramen with chopsticks while noodles, broth droplets and
the cup lid escape in zero gravity.

`main.py` is a fully deterministic, stdlib-only procedural illustration:
it rasterizes vector-style shapes at 2x, box-downsamples for
anti-aliasing, and writes a 1024x1024 PNG to `/output/entry.png`.
No network, no randomness, no wall-clock, no secrets, no dependencies.

Run locally: `python3 -P -s main.py` (writes `/output/entry.png`;
pass a path argument to write elsewhere for testing).
