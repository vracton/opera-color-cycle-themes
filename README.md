# Living Worlds for Opera One

A native live-layer theme with all 22 of Mark Ferrari's Living Worlds scene variants available as separate wallpapers. Its WebGPU canvas is embedded inside Opera's existing start page.

## Installation

The scene assets have already been generated in the local checkout.

1. Open `opera://extensions` and enable Developer mode.
2. Click **Load unpacked** and select this repository's `theme` folder.
3. Open `opera://themes` and select **Living Worlds**.
4. Choose a scene and weather under **Wallpaper**. Adjust the **Color** slider to position the crop, then select **Set Theme**.
5. Open a new tab to see the wallpaper on Opera's native Speed Dial.

For an existing installation, load the unpacked folder again to update to version 0.5.0, then reselect Living Worlds. Choose **Reset Theme** to clear the previous version's color settings. Return to the theme editor to switch scenes and weather. The theme provides a dark browser theme.

## Crop positioning

The Color slider pans along the axis that loses a greater fraction of the original artwork. It moves vertically in wide windows and horizontally in tall windows. The other axis stays centered. The left end shows the top or left edge; the right end shows the bottom or right edge. The 51% tick centers the artwork exactly.

Opera One 142 offers 34 ticks on this slider. The background color encodes the tick with the total of its RGB channels increasing by exactly one per tick, from RGB (13, 21, 27) to RGB (23, 32, 39). The original background color, RGB (18, 27, 33), sits at the center tick. The browser's accent color is fixed, and each background channel stays within six levels of the original.

## Build from a fresh checkout

Python and Pillow are used once to import artwork. Opera needs no Python process or web server after installation.

```powershell
python -m pip install -r requirements.txt
python tools/import_scenes.py
```

The importer reads the original [Living Worlds demo](https://www.effectgames.com/demos/worlds/) data and produces local indexed pixel bytes, palette keyframes, animation parameters and preview images. Cached source data and generated artwork are ignored by Git. The artwork is by Mark J. Ferrari and the original color-cycling implementation is by Joseph Huckaby. [Background on the artwork](https://www.effectgames.com/effect/article-Q_A_with_Mark_J_Ferrari.html).

## Rendering

- JavaScript calculates the original 256-color palette once per frame, using the local clock and a monotonic animation timer. Lighting interpolation is cached per second, and the original double-precision cycling math is preserved.
- WebGPU uploads the indexed source image once and a 1 KiB palette texture per frame. The full-screen shader uses two direct texel loads per output pixel and integer cover scaling with adjustable cropping.
- The live canvas sizes its backing texture to the physical size of the wallpaper, avoiding the resolution cap of Opera's native shader layer. It targets up to 120 FPS on AC power and 30 FPS on battery.
- Opera throttles background rendering. The crop position is checked eight times per second while visible. If the theme preview has suspended animation frames, the wallpaper redraws when the slider changes.

## Verification

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/verify_shader.py
node tests/verify_frame_rate.mjs
node tests/verify_controls.mjs
```

The tests compare 220 GPU frames from all 22 variants against the original palette calculations, and verify exact centered and panned cropping at 1280 Ã— 720, 2880 Ã— 1500 and 2849 Ã— 1507. The native gallery and rendering were checked in Opera One 142.0.6098.45 using temporary profiles, including an exact 5x physical pixel grid at 200% device scaling. Synthetic Chromium device-scale emulation reported CSS-sized backing pixels and can produce blur. Native Opera's 200% scaling test did not exhibit that issue.
