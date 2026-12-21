import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { cropPositionFromColor, cropGeometry } from "../theme/crop.js";

const catalog = JSON.parse(readFileSync(new URL("../theme/catalog.json", import.meta.url)));
const manifest = JSON.parse(readFileSync(new URL("../theme/manifest.json", import.meta.url)));
const variants = catalog.flatMap(group => group.variants);
const wallpapers = manifest.mod.payload.wallpaper;
assert.equal(catalog.length, 12);
assert.equal(variants.length, 22);
assert.equal(wallpapers.length, variants.length);
assert.equal(new Set(wallpapers.map(wallpaper => wallpaper.id)).size, variants.length);
for (let index = 0; index < variants.length; index++) {
    const slug = variants[index].slug;
    const resource = wallpapers[index].dark.groups[0].layers[0].resource;
    assert.equal(resource, `scenes/${slug}/index.html`);
    assert.ok(existsSync(new URL(`../theme/${resource}`, import.meta.url)));
    assert.equal(wallpapers[index].dark.preview["176x124"], `scenes/${slug}/preview.png`);
}
console.log("All 22 wallpaper variants passed.");


// The calibrated palette gives a distinct RGB sum for all 34 native ticks.
const background = manifest.mod.vibe["color-sets"].dark[0].background;
const delta = manifest.mod.vibe.saturation_range.dark;
assert.deepEqual(background, manifest.mod.payload.theme[0].dark.background);
const positions = [];
for (let tick = 0; tick < 34; tick++) {
    const t = tick * 0.03;
    const h = background.h + delta.h * t;
    const s = (background.s + delta.s * t) / 100;
    const l = (background.l + delta.l * t) / 100;
    // For this dark palette's hue sector, red is the minimum channel,
    // blue the maximum, and green is between them.
    const r = 255 * l * (1 - s);
    const b = 255 * l * (1 + s);
    const g = r + (b - r) * (240 - h) / 60;
    const rgb = [r, g, b].map(Math.round);
    assert.equal(rgb.reduce((sum, channel) => sum + channel, 0), 61 + tick);
    positions.push(cropPositionFromColor(`rgb(${rgb.join(", ")})`));
}
assert.equal(positions[0], 0);
assert.equal(positions[17], 0.5);
assert.equal(positions[33], 1);
assert.ok(positions.every((position, index) => index === 0 || position > positions[index - 1]));
assert.equal(cropPositionFromColor("invalid"), 0.5);
assert.equal(cropPositionFromColor("rgb(55, 80, 97)"), 0.5);

for (const [width, height, position, expected] of [
    [640, 480, 0, [1, 0, 0, 0]],
    [1280, 720, 0, [2, 0, 0, 0]],
    [1280, 720, 0.5, [2, 0, -120, 0]],
    [1280, 720, 1, [2, 0, -240, 0]],
    [2880, 1500, 0, [5, -160, 0, 0]],
    [2880, 1500, 0.5, [5, -160, -450, 0]],
    [2880, 1500, 1, [5, -160, -900, 0]],
    [720, 1280, 0, [3, 0, -80, 0]],
    [720, 1280, 0.5, [3, -600, -80, 0]],
    [720, 1280, 1, [3, -1200, -80, 0]],
    [2849, 1507, 0.75, [5, -176, -670, 0]],
]) {
    assert.deepEqual(Array.from(cropGeometry(640, 480, width, height, position)), expected);
}
console.log("All 34 crop positions and integer pan geometry passed.");
