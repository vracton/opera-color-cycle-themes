# Living Worlds for Opera One

A native shader theme with Mark Ferrari's Winter Forest – Snow and Mountain Stream – Clear scenes. It runs locally inside Opera's existing start page using its WebGPU wallpaper renderer.

## Installation

The textures have already been generated in the local checkout.

1. Open `opera://extensions` and enable Developer mode.
2. Click **Load unpacked** and select this repository's `theme` folder.
3. Open `opera://themes` and select **Living Worlds**.
4. Choose a scene under **Wallpaper**. Keep **Animated** enabled and select **Set Theme**.
5. Open a new tab to see the wallpaper on Opera's native Speed Dial.

Return to the theme editor to switch scenes. The MVP provides a dark browser theme.

## Build from a fresh checkout

Python and Pillow are used once to import artwork. Opera needs no Python process or web server after installation.

```powershell
python -m pip install -r requirements.txt
python tools/import_scenes.py
```

The importer reads the original [Living Worlds demo](https://www.effectgames.com/demos/worlds/) data and converts its indexed images and palettes into local PNG textures. Cached source data and generated artwork are ignored by Git. The artwork is by Mark J. Ferrari and the original color-cycling implementation is by Joseph Huckaby. [Background on the artwork](https://www.effectgames.com/effect/article-Q_A_with_Mark_J_Ferrari.html).

## Rendering

- Each image texel carries a palette index and cycle metadata. Both scenes have disjoint forward and reverse animation ranges.
- The palette atlas contains time-of-day keyframes, a five-minute interval lookup, and the original BlendShift rounding tables. The shader interpolates integer RGB values without scanning the cycle list.
- Opera supplies the local clock, elapsed animation time and rendering resolution through its native uniforms. The shader uses integer cover scaling with direct texel loads and centered cropping.
- Opera controls the actual frame rate and animation suspension. Its shader render area is capped at approximately 921,600 pixels, so larger displays can be subject to additional browser upscaling. Exact timing is limited by the precision of Opera's elapsed-time uniform. Exceptional JavaScript phase rounding is reproduced for the first 24 hours of continuous animation.

## Verification

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/verify_shader.py
```

The tests compare the GPU's output against the original palette calculations at multiple times of day and cycle phases, and verify a 2x integer-scaled center crop. The native theme gallery and wallpaper rendering were checked using Opera One 142.0.6098.45 in a temporary profile.
