"""Generate local indexed images and palette data from the Living Worlds demo."""

import bisect
import json
import re
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / "theme"
CACHE = ROOT / ".cache"
SOURCE = "https://www.effectgames.com/demos/worlds/cache/"
CATALOG = json.loads((THEME / "catalog.json").read_text(encoding="utf-8"))
SCENES = {variant["slug"]: variant["source"] for group in CATALOG for variant in group["variants"]}
REMAPS = {variant["slug"]: group.get("remap", {}) for group in CATALOG for variant in group["variants"]}

SIZE = (640, 480)


def fetch_scene(filename):
    CACHE.mkdir(exist_ok=True)
    path = CACHE / filename
    if not path.exists():
        with urllib.request.urlopen(SOURCE + filename, timeout=30) as response:
            source = response.read()
        path.write_bytes(source)
    source = path.read_text(encoding="utf-8").strip()
    prefix = "CanvasCycle.initScene("
    if not source.startswith(prefix) or not source.endswith(");"):
        raise ValueError(f"Unexpected scene format: {filename}")
    # The site delivers an object literal. Convert it to JSON without executing it.
    literal = source[len(prefix):-2]
    literal = re.sub(r'([{,])\s*([A-Za-z_$][\w$]*)\s*:', r'\1"\2":', literal)
    return json.loads(literal.replace("'", '"'))


def validate_indexed_image(scene):
    base = scene["base"]
    if (base["width"], base["height"]) != SIZE:
        raise ValueError("Unexpected source dimensions")
    pixels = base["pixels"]
    if len(pixels) != SIZE[0] * SIZE[1] or not all(0 <= i < 256 for i in pixels):
        raise ValueError("Invalid indexed image")
    animated = set()
    for cycle in base["cycles"]:
        if not cycle["rate"]:
            continue
        low, high = cycle["low"], cycle["high"]
        if cycle["reverse"] not in (0, 2) or not 0 <= low <= high < 256:
            raise ValueError(f"Unsupported cycle: {cycle}")
        indices = set(range(low, high + 1))
        if animated & indices:
            raise ValueError(f"Overlapping animation cycles: {cycle}")
        animated.update(indices)


def apply_remap(scene, remap):
    # Living Worlds applies these scene-specific color corrections to every
    # time-of-day palette during initialization.
    for palette in scene["palettes"].values():
        for index, color in remap.items():
            palette["colors"][int(index)] = color


def make_live_scene(scene):
    """Pack the original palette keyframes and animation ranges for the live layer."""
    base = scene["base"]
    keys = palette_keys(scene)
    palettes = {
        name: [channel for color in scene["palettes"][name]["colors"] for channel in color]
        for _, name in keys
    }
    return {
        "width": base["width"],
        "height": base["height"],
        "timeline": keys,
        "palettes": palettes,
        "cycles": [cycle for cycle in base["cycles"] if cycle["rate"]],
    }


def palette_keys(scene):
    keys = sorted((int(second), name) for second, name in scene["timeline"].items())
    if not keys or any(not 0 <= second < 86400 for second, _ in keys):
        raise ValueError("Invalid timeline")
    for _, name in keys:
        colors = scene["palettes"][name]["colors"]
        if len(colors) != 256 or any(len(color) != 3 or any(not 0 <= channel < 256 for channel in color) for color in colors):
            raise ValueError(f"Invalid palette: {name}")
    return keys


def palette_interval(keys, second):
    offsets = [offset for offset, _ in keys]
    i = bisect.bisect_right(offsets, second)
    before = keys[i - 1]
    after = keys[i % len(keys)]
    return before, after


def base_palette(scene, second):
    before, after = palette_interval(palette_keys(scene), second)
    elapsed = (second - before[0]) % 86400
    duration = (after[0] - before[0]) % 86400
    a = scene["palettes"][before[1]]["colors"]
    b = scene["palettes"][after[1]]["colors"]
    if not duration:
        return a
    return [
        tuple((x * (duration - elapsed) + y * elapsed) // duration for x, y in zip(c, d))
        for c, d in zip(a, b)
    ]


def make_preview(scene):
    colors = base_palette(scene, 12 * 3600)
    image = Image.new("RGB", SIZE)
    image.putdata([tuple(colors[index]) for index in scene["base"]["pixels"]])
    return image


def make_theme_assets():
    picker = THEME / "color-picker"
    picker.mkdir(parents=True, exist_ok=True)
    for filename, color in (("accent.png", (98, 147, 152)), ("background.png", (19, 28, 34))):
        Image.new("RGB", (256, 256), color).save(picker / filename)
    # A small original icon, independent of the downloaded artwork.
    icon = Image.new("RGB", (218, 218), (19, 28, 34))
    draw = ImageDraw.Draw(icon)
    draw.rectangle((38, 45, 179, 173), fill=(49, 85, 98))
    draw.rectangle((124, 66, 151, 93), fill=(239, 220, 161))
    draw.polygon([(38, 145), (82, 91), (130, 153), (179, 115), (179, 173), (38, 173)], fill=(98, 147, 152))
    draw.rectangle((38, 157, 179, 173), fill=(37, 69, 80))
    icon.save(THEME / "icon.png")


def main():
    for slug, filename in SCENES.items():
        print(f"Importing {slug}...")
        scene = fetch_scene(filename)
        apply_remap(scene, REMAPS[slug])
        folder = THEME / "scenes" / slug
        folder.mkdir(parents=True, exist_ok=True)
        validate_indexed_image(scene)
        (folder / "indices.bin").write_bytes(bytes(scene["base"]["pixels"]))
        (folder / "scene.json").write_text(json.dumps(make_live_scene(scene), separators=(",", ":")), encoding="utf-8")
        make_preview(scene).save(folder / "preview.png", optimize=True)
    make_theme_assets()
    print("Local live wallpaper assets are ready.")


if __name__ == "__main__":
    main()

