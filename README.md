# Living Worlds for Opera One

A native live-layer theme with all 22 of Mark Ferrari's Living Worlds scene variants grouped into 12 wallpapers. Its WebGPU canvas is embedded inside Opera's existing start page.

## Installation

The scene assets have already been generated in the local checkout.

1. Open `opera://extensions` and enable Developer mode.
2. Click **Load unpacked** and select this repository's `theme` folder.
3. Open `opera://themes` and select **Living Worlds**.
4. Choose a scene under **Wallpaper** and use the **Color** slider to select its weather. Select **Set Theme**.
5. Open a new tab to see the wallpaper on Opera's native Speed Dial.

For an existing installation, load the unpacked folder again to update to version 0.4.0, then reselect Living Worlds. Return to the theme editor to switch scenes and weather. The theme provides a dark browser theme.

## Weather selection

The native **Color** slider selects the weather within the chosen wallpaper. Two variants split at 50%, and three variants split at one-third and two-thirds. Opera One 142 moves this slider in 3% steps, so the first available ticks after the boundaries are 51%, 36% and 69%. The slider also changes the browser background shade, from 10% to 30% lightness. The accent stays constant.

Jungle Waterfall progresses from Clear to Cloudy to Rain, and Haunted Ruins from Early October Clear to Late October Clear to Rain. A wallpaper with one variant uses the same scene throughout the slider.

The wallpaper reads Opera's background-color CSS environment variable and decodes the slider position. Selection works in the native preview and uses the browser's saved theme configuration. No separate extension is required.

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
- Opera throttles background rendering. Weather is checked at most eight times per second in visible scenes with multiple variants. The theme preview can update the selected variant while animation frames are suspended.

## Verification

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/verify_shader.py
node tests/verify_frame_rate.mjs
node tests/verify_controls.mjs
```

The tests compare 220 GPU frames from all 22 variants against the original palette calculations, and verify exact center cropping at 1280 Ã— 720, 2880 Ã— 1500 and 2849 Ã— 1507. The native gallery and rendering were checked in Opera One 142.0.6098.45 using temporary profiles, including an exact 5x physical pixel grid at 200% device scaling. Synthetic Chromium device-scale emulation reported CSS-sized backing pixels and can produce blur. Native Opera's 200% scaling test did not exhibit that issue.
