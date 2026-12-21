"""Generate local, GPU-ready textures from the original Living Worlds demo."""

import bisect
import json
import math
import re
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / "theme"
CACHE = ROOT / ".cache"
SOURCE = "https://www.effectgames.com/demos/worlds/cache/"
SCENES = {
    "winter-forest-snow": "V26SNOW-01January-jansnowscpt.js",
    "mountain-stream-clear": "V19-02February-febclrscpt.js",
}

# The high four metadata bits index this shared table in the shader.
# Negative rates represent the demo's reversed (mode 2) cycles.
RATES = (0, 4914, 3762, -4914, 3147, 1995, -1842, 1842, 1074, 1689)
TICK = 300
SLOTS = 86400 // TICK
ATLAS_WIDTH = 1024
TIMELINE_ROW = SLOTS
BLEND_ROW = SLOTS + 1
ROUNDING_ROW = SLOTS + 2
ROUNDING_LIMIT_MS = 86_400_000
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


def make_index_texture(scene):
    base = scene["base"]
    if (base["width"], base["height"]) != SIZE:
        raise ValueError("Unexpected source dimensions")
    pixels = base["pixels"]
    if len(pixels) != SIZE[0] * SIZE[1] or not all(0 <= i < 256 for i in pixels):
        raise ValueError("Invalid indexed image")
    metadata = [(i, 0, 0) for i in range(256)]
    for cycle in base["cycles"]:
        if not cycle["rate"]:
            continue
        low, high = cycle["low"], cycle["high"]
        size = high - low + 1
        reverse = cycle["reverse"]
        if reverse not in (0, 2) or not 1 <= size <= 15:
            raise ValueError(f"Unsupported cycle: {cycle}")
        rate = cycle["rate"] * (-1 if reverse == 2 else 1)
        rate_code = RATES.index(rate)
        for index in range(low, high + 1):
            if metadata[index][2]:
                raise ValueError(f"Overlapping animation cycles at {index}")
            metadata[index] = (index, low, (rate_code << 4) | size)
    image = Image.new("RGB", SIZE)
    image.putdata([metadata[index] for index in pixels])
    return image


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
    if not keys or any(second % TICK or not 0 <= second < 86400 for second, _ in keys):
        raise ValueError("Timeline is incompatible with five-minute lookup slots")
    for _, name in keys:
        if len(scene["palettes"][name]["colors"]) != 256:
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


def make_rounding_texture():
    # The original uses binary64 division and multiplication before flooring.
    # At mathematically integral phase boundaries, rounding can put the result
    # one hundredth below the exact rational. Pack those exceptional ticks into
    # a compact lookup, shared by all scenes and both directions of a rate.
    data = bytearray()
    for rate in dict.fromkeys(abs(rate) for rate in RATES if rate):
        step = 2800 // math.gcd(rate, 2800)
        count = (ROUNDING_LIMIT_MS + step - 1) // step
        packed = bytearray(((count + 23) // 24) * 3)
        divisor = 1000 / (rate / 280)
        for tick in range(count):
            millis = tick * step
            reference = math.floor(millis / divisor * 100)
            exact = millis * rate // 2800
            if reference == exact - 1:
                packed[tick // 8] |= 1 << (tick % 8)
        data.extend(packed)
    row_bytes = ATLAS_WIDTH * 3
    height = (len(data) + row_bytes - 1) // row_bytes
    data.extend(b"\x00" * (height * row_bytes - len(data)))
    return Image.frombytes("RGB", (ATLAS_WIDTH, height), bytes(data))


def make_palette_texture(scene, rounding):
    keys = palette_keys(scene)
    atlas = Image.new("RGB", (ATLAS_WIDTH, ROUNDING_ROW + rounding.height))
    for second, name in keys:
        row = Image.new("RGB", (256, 1))
        row.putdata([tuple(color) for color in scene["palettes"][name]["colors"]])
        atlas.paste(row, (0, second // TICK))

    for slot in range(SLOTS):
        before, after = palette_interval(keys, slot * TICK)
        start = before[0] // TICK
        end = after[0] // TICK
        if before[1] == after[1]:
            end = start
        packed = start | (end << 9)
        atlas.putpixel((slot, TIMELINE_ROW), (packed & 255, (packed >> 8) & 255, packed >> 16))

    # Preserve the original JavaScript BlendShift rounding, including its
    # floating-point truncation of the fractional phase to hundredths.
    for phase in range(ATLAS_WIDTH):
        amount = phase / 100
        frame = math.floor((amount - math.floor(amount)) * 100)
        atlas.putpixel((phase, BLEND_ROW), (frame, 0, 0))
    atlas.paste(rounding, (0, ROUNDING_ROW))
    return atlas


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
    from PIL import ImageDraw
    draw = ImageDraw.Draw(icon)
    draw.rectangle((38, 45, 179, 173), fill=(49, 85, 98))
    draw.rectangle((124, 66, 151, 93), fill=(239, 220, 161))
    draw.polygon([(38, 145), (82, 91), (130, 153), (179, 115), (179, 173), (38, 173)], fill=(98, 147, 152))
    draw.rectangle((38, 157, 179, 173), fill=(37, 69, 80))
    icon.save(THEME / "icon.png")


def main():
    rounding = make_rounding_texture()
    for slug, filename in SCENES.items():
        print(f"Importing {slug}...")
        scene = fetch_scene(filename)
        folder = THEME / "scenes" / slug
        folder.mkdir(parents=True, exist_ok=True)
        make_index_texture(scene).save(folder / "indices.png", optimize=True)
        make_palette_texture(scene, rounding).save(folder / "palette.png", optimize=True)
        (folder / "indices.bin").write_bytes(bytes(scene["base"]["pixels"]))
        (folder / "scene.json").write_text(json.dumps(make_live_scene(scene), separators=(",", ":")), encoding="utf-8")
        make_preview(scene).save(folder / "preview.png", optimize=True)
    make_theme_assets()
    print("Local theme textures are ready.")


if __name__ == "__main__":
    main()

