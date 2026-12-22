# Opera Color Cycle Themes

Mark Ferrari's Living Worlds as an animated, time-synchronized theme for Opera One. Choose from 22 scene and weather variations with crisp integer-scaled pixel art, a full-browser wallpaper, and a subtle dithered vignette.

![Jungle Waterfall in Opera One during the day](docs/images/jungle-waterfall.gif)

## Install

1. Install [Python 3](https://www.python.org/downloads/) and clone or download this repository.
2. Open a terminal in the repository's folder and generate the wallpaper assets:

   ```sh
   python -m pip install -r requirements.txt
   python tools/import_scenes.py
   ```

3. Open `opera://extensions` in Opera One, enable **Developer mode**, and click **Load unpacked**.
4. Select the repository's `theme` folder.
5. Open `opera://themes`, choose **Living Worlds**, and select a wallpaper from the gallery. Click **Set Theme**.

## Use

- Select any scene or weather variation from the theme's Wallpaper gallery.
- Move the **Color** slider to adjust the crop along the vertical or horizontal axis. The 51% position centers the artwork.
- The scene's lighting follows your computer's local time. Color cycling runs at up to 120 FPS on AC power and 30 FPS on battery.

To update an existing installation, load the unpacked theme folder again and reselect Living Worlds.

![Winter Forest in Opera One at dusk](docs/images/winter-forest.gif)

Both previews were recorded in Opera One with sample tabs and fixed times of day.

## Credits

Original artwork by Mark J. Ferrari, with color cycling by Joseph Huckaby. The importer generates local wallpaper assets from the [Living Worlds demo](https://www.effectgames.com/demos/worlds/). WebGPU renders the scenes entirely inside Opera.
