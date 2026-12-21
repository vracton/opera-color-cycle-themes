"""Compare the live WebGPU renderer against the demo's palette algorithm.

Run with Python Playwright and a Chromium browser installed.
"""
import base64
import math
import sys
import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from import_scenes import SCENES, REMAPS, SIZE, THEME, fetch_scene, palette_keys, palette_interval

CASES = [
    (0, 0), (25001, 413), (27000, 1234), (43200, 17205), (64001, 56000),
    (86399, 1234567), (43200, 80), (25001, 31000), (27000, 53200),
    (43200, 86431000),
]


def fade(a, b, elapsed, duration):
    if not duration:
        return a
    return tuple(math.floor(x + (y - x) * elapsed / duration) for x, y in zip(a, b))


def demo_colors(scene, second, millis, remap):
    before, after = palette_interval(palette_keys(scene), second)
    elapsed = (second - before[0]) % 86400
    duration = (after[0] - before[0]) % 86400
    a = list(scene["palettes"][before[1]]["colors"])
    b = list(scene["palettes"][after[1]]["colors"])
    for index, rgb in remap.items():
        a[int(index)] = rgb
        b[int(index)] = rgb
    colors = [fade(c, d, elapsed, duration) for c, d in zip(a, b)]
    for cycle in scene["base"]["cycles"]:
        if not cycle["rate"]:
            continue
        low, high = cycle["low"], cycle["high"]
        size = high - low + 1
        rate = cycle["rate"] / 280
        amount = (math.floor(millis / (1000 / rate) * 100) % (size * 100)) / 100
        shift = math.floor(amount)
        weight = math.floor((amount - shift) * 100)
        active = colors[low:high + 1]
        if cycle["reverse"] == 2:
            active.reverse()
        active = [active[(i - shift) % size] for i in range(size)]
        active = [fade(active[i], active[(i - 1) % size], weight, 100) for i in range(size)]
        if cycle["reverse"] == 2:
            active.reverse()
        colors[low:high + 1] = active
    return colors


GPU_RENDER = """
async ({slug, cases, width, height, position = 0.5}) => {
    const {PaletteAnimator} = await import("/palette.js");
    const {createRenderer} = await import("/renderer.js");
    const scene = await fetch(`/scenes/${slug}/scene.json`).then(r=>r.json());
    const indices = await fetch(`/scenes/${slug}/indices.bin`).then(r=>r.arrayBuffer());
    const shader = await fetch("/shaders/live.wgsl").then(r=>r.text());
    const adapter = await navigator.gpu.requestAdapter();
    if (!adapter) throw Error("No WebGPU adapter");
    const device = await adapter.requestDevice();
    const renderer = await createRenderer(device,"rgba8unorm",scene,new Uint8Array(indices),shader);
    const animator = new PaletteAnimator(scene);
    renderer.resize(width,height,position);
    const rowBytes = Math.ceil(width*4/256)*256;
    const buffer = device.createBuffer({size:rowBytes*height,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});
    const target = device.createTexture({size:[width,height],format:"rgba8unorm",usage:GPUTextureUsage.RENDER_ATTACHMENT|GPUTextureUsage.COPY_SRC});
    const results=[];
    for (const [seconds,millis] of cases) {
        const command=device.createCommandEncoder();
        renderer.encode(command,target.createView(),animator.frame(seconds,millis));
        command.copyTextureToBuffer({texture:target},{buffer,bytesPerRow:rowBytes},[width,height]);
        device.queue.submit([command.finish()]);
        await buffer.mapAsync(GPUMapMode.READ);
        const bytes=new Uint8Array(buffer.getMappedRange());
        let binary="";
        for(let y=0;y<height;y++){
            binary+=String.fromCharCode(...bytes.subarray(y*rowBytes,y*rowBytes+width*4));
        }
        results.push(btoa(binary));
        buffer.unmap();
    }
    device.destroy();
    return results;
}
"""


def expected_frame(scene, case, remap):
    palette = demo_colors(scene, *case, remap)
    reference = [bytes((*color, 255)) for color in palette]
    return b"".join(reference[i] for i in scene["base"]["pixels"])


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def expected_scaled(scene, case, width, height, remap, position=0.5):
    native = Image.frombytes("RGBA", SIZE, expected_frame(scene, case, remap))
    scale = math.ceil(max(width / SIZE[0], height / SIZE[1]))
    scaled_width, scaled_height = SIZE[0] * scale, SIZE[1] * scale
    if width * SIZE[1] > height * SIZE[0]:
        left = (scaled_width - width + 1) // 2
        top = math.floor((scaled_height - height) * position + 0.5)
    else:
        left = math.floor((scaled_width - width) * position + 0.5)
        top = (scaled_height - height + 1) // 2
    return native.resize((scaled_width, scaled_height), Image.Resampling.NEAREST).crop(
        (left, top, left + width, top + height)).tobytes()


def main():
    handler = functools.partial(QuietHandler, directory=str(THEME))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--enable-unsafe-webgpu", "--use-angle=swiftshader"])
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{server.server_port}/manifest.json")
                for slug, filename in SCENES.items():
                    scene = fetch_scene(filename)
                    remap = REMAPS[slug]
                    pixels = scene["base"]["pixels"]
                    actual = page.evaluate(GPU_RENDER, dict(slug=slug, cases=CASES, width=SIZE[0], height=SIZE[1]))
                    for case, result in zip(CASES, actual):
                        expected = expected_frame(scene, case, remap)
                        rendered = base64.b64decode(result)
                        if rendered != expected:
                            differences = [(i, pixels[i], tuple(expected[i*4:i*4+4]), tuple(rendered[i*4:i*4+4]))
                                for i in range(len(pixels)) if expected[i*4:i*4+4] != rendered[i*4:i*4+4]]
                            raise AssertionError(f"{slug} {case}: {len(differences)} mismatched pixels, examples {differences[:5]}")
                        print(f"{slug} {case}: exact match ({len(pixels):,} pixels)")
                    if slug in ("winter-forest-snow", "mountain-stream-clear"):
                        case = (43200, 1234)
                        for width, height in ((1280, 720), (2880, 1500), (2849, 1507)):
                            actual = page.evaluate(GPU_RENDER, dict(slug=slug, cases=[case], width=width, height=height))
                            assert base64.b64decode(actual[0]) == expected_scaled(scene, case, width, height, remap), (
                                f"{slug}: integer crop mismatch at {width}x{height}")
                            print(f"{slug} {width}x{height}: exact integer scale and center crop")
                    if slug == "winter-forest-snow":
                        case = (43200, 1234)
                        for width, height, position in ((1280, 720, 0), (1280, 720, 1),
                                                        (720, 1280, 0), (720, 1280, 1),
                                                        (2849, 1507, 0.75)):
                            actual = page.evaluate(GPU_RENDER, dict(slug=slug, cases=[case], width=width,
                                                                   height=height, position=position))
                            expected = expected_scaled(scene, case, width, height, remap, position)
                            assert base64.b64decode(actual[0]) == expected, (
                                f"{slug}: integer crop mismatch at {width}x{height}, position {position}")
                            print(f"{slug} {width}x{height}, position {position}: exact integer pan")
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
