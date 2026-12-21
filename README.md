# Living Worlds for Opera One

A native live-layer theme with all 22 of Mark Ferrari's Living Worlds scene variants grouped into 12 wallpapers. Its WebGPU canvas is embedded inside Opera's existing start page.

## Installation

The scene assets have already been generated in the local checkout.

1. Open `opera://extensions` and enable Developer mode.
2. Click **Load unpacked** and select this repository's `theme` folder.
3. Open `opera://themes` and select **Living Worlds**.
4. Choose a scene under **Wallpaper**. Select **Set Theme**.
5. Open a new tab to see the wallpaper on Opera's native Speed Dial.

For an existing installation, load the unpacked folder again to update to version 0.3.0, then reselect Living Worlds. Return to the theme editor to switch scenes. The theme provides a dark browser theme.

## Build from a fresh checkout

Python and Pillow are used once to import artwork. Opera needs no Python process or web server after installation.

```powershell
python -m pip install -r requirements.txt
python tools/import_scenes.py
```

The importer reads the original [Living Worlds demo](https://www.effectgames.com/demos/worlds/) data and produces local indexed pixel bytes, palette keyframes, animation parameters and preview images. Cached source data and generated artwork are ignored by Git. The artwork is by Mark J. Ferrari and the original color-cycling implementation is by Joseph Huckaby. [Background on the artwork](https://www.effectgames.com/effect/article-Q_A_with_Mark_J_Ferrari.html).

## Rendering

- JavaScript calculates the original 256-color palette once per frame, using the local clock and a monotonic animation timer. Lighting interpolation is cached per second, and the original double-precision cycling math is preserved.
- WebGPU uploads the indexed source image once and a 1 KiB palette texture per frame. The full-screen shader uses two direct texel loads per output pixel and integer cover scaling with centered cropping.
- The live canvas sizes its backing texture to the physical size of the wallpaper, avoiding the resolution cap of Opera's native shader layer. It targets up to 120 FPS on AC power and 30 FPS on battery.
- Opera throttled background rendering in the isolated browser test, but the native Animated toggle did not suspend the live canvas. Explicit focus-loss suspension has not been implemented.

## Verification

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/verify_shader.py
node tests/verify_frame_rate.mjs
node tests/verify_controls.mjs
```

The tests compare the GPU's output against the original palette calculations at multiple times of day and cycle phases, and verify exact center cropping at 1280 Ã— 720, 2880 Ã— 1500 and 2849 Ã— 1507. The native gallery and rendering were checked in Opera One 142.0.6098.45 using temporary profiles, including an exact 5x physical pixel grid at 200% device scaling. Synthetic Chromium device-scale emulation reported CSS-sized backing pixels and can produce blur. Native Opera's 200% scaling test did not exhibit that issue.
